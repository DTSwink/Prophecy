"""Prophecy Sound Studio — a native, offline Windows WAV workbench."""
from __future__ import annotations

import argparse
from collections import deque
import ctypes
from dataclasses import replace, asdict
import json
import logging
import math
import os
import subprocess
from pathlib import Path
import sys
import threading
import time
import traceback

import numpy as np
import sounddevice as sd
from scipy.signal import resample_poly
from PySide6.QtCore import Qt, QObject, Signal, QRunnable, QThreadPool, QTimer, QUrl, QLockFile, QRectF, QPointF, QEvent,QPoint,QModelIndex
from PySide6.QtGui import QColor, QPainter, QPen, QPainterPath, QFont, QIcon, QDesktopServices, QShortcut, QKeySequence, QWindow
from PySide6.QtWidgets import (QApplication, QMainWindow, QWidget, QFrame, QLabel, QPushButton,
    QVBoxLayout, QHBoxLayout, QGridLayout, QSlider, QDoubleSpinBox, QLineEdit, QListWidget,
    QListWidgetItem, QFileDialog, QComboBox, QCheckBox, QScrollArea, QSplitter, QMessageBox,
    QProgressBar, QSizePolicy, QTabWidget, QToolTip,QAbstractSpinBox,QTextEdit,QPlainTextEdit,QAbstractItemView,QMenu)

from audio_engine import (APP_ID, HERE, DEFAULT_SOURCE, DEFAULT_TARGET, DATA_DIR, Settings,
                          load_audio, render, save_render, atomic_json, output_stem, generation_stem, Cancelled, RenderCache)
from visual_audio import analyze, frequency_color
from creative_audio import trim_duration,trim_samples

from studio_theme import STYLE, MUTED
from audio_player import Player



def label(text, kind=None):
    w = QLabel(text)
    if kind:
        w.setObjectName(kind)
    return w


def button(text, fn, kind=None):
    w = QPushButton(text)
    w.clicked.connect(fn)
    if kind:
        w.setObjectName(kind)
    return w


def panel(title=None, subtitle=None):
    frame = QFrame()
    frame.setObjectName('panel')
    layout = QVBoxLayout(frame)
    layout.setContentsMargins(16, 14, 16, 14)
    layout.setSpacing(10)
    if title:
        layout.addWidget(label(title, 'section'))
    if subtitle:
        note = label(subtitle, 'muted')
        note.setWordWrap(True)
        layout.addWidget(note)
    return frame, layout


class StatusLabel(QLabel):
    """One top-bar message area; warnings survive transport/progress updates."""
    def __init__(self):
        super().__init__()
        self.message='Choose a WAV to begin.';self.problem='';self.tone='warning'
        self.setWordWrap(True);self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setFixedHeight(36)
        self.setSizePolicy(QSizePolicy.Policy.Ignored,QSizePolicy.Policy.Fixed)
        self.refresh()

    def setText(self,text):
        self.message=text.replace('\n',' ');self.refresh()

    def set_problem(self,text,tone='warning'):
        self.problem=text.replace('\n',' ');self.tone=tone;self.refresh()

    def clear_problem(self):
        self.problem='';self.refresh()

    def refresh(self):
        text=self.problem or self.message
        super().setText(text)
        color=('#ffb0bd' if self.tone=='error' else '#efc38a') if self.problem else MUTED
        self.setStyleSheet(f'color:{color};font-size:11px;')


class Control(QWidget):
    changed = Signal()

    def __init__(self, title, low, high, default, step=1, suffix='', tip=''):
        super().__init__()
        self.factor = 1 / step
        self.default = default
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(7)
        row = QHBoxLayout()
        row.addWidget(label(title))
        self.reset_button=button('↺',lambda:self.set_value(self.default),'knobReset')
        row.addStretch()
        self.spin = QDoubleSpinBox()
        self.spin.setRange(low, high)
        self.spin.setSingleStep(step)
        self.spin.setDecimals(0 if step >= 1 else (3 if step <= .001 else 1))
        self.spin.setSuffix(suffix)
        self.spin.setFixedWidth(108)
        self.spin.setKeyboardTracking(False)
        self.spin.setButtonSymbols(QDoubleSpinBox.ButtonSymbols.UpDownArrows)
        row.addWidget(self.spin)
        layout.addLayout(row)
        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.setRange(round(low*self.factor), round(high*self.factor))
        self.slider.setSingleStep(1)
        slider_row=QHBoxLayout();slider_row.setSpacing(3)
        slider_row.addWidget(self.slider,1);slider_row.addWidget(self.reset_button)
        layout.addLayout(slider_row)
        self.spin.valueChanged.connect(self.from_spin)
        self.slider.valueChanged.connect(self.from_slider)
        self.set_value(default)
        self.slider.mouseDoubleClickEvent = lambda event: self.set_value(self.default)

    def from_spin(self, value):
        self.slider.blockSignals(True)
        self.slider.setValue(round(value*self.factor))
        self.slider.blockSignals(False)
        self.changed.emit()

    def from_slider(self, value):
        self.spin.setValue(value/self.factor)

    def value(self):
        return self.spin.value()

    def set_value(self, value):
        self.spin.setValue(value)
        self.slider.setValue(round(value*self.factor))

    def set_max(self, maximum):
        self.spin.setMaximum(maximum)
        self.slider.setMaximum(round(maximum*self.factor))


class WorkerSignals(QObject):
    done = Signal(object)
    ready = Signal(object)
    error = Signal(str)
    progress = Signal(str)


class Worker(QRunnable):
    def __init__(self, fn):
        super().__init__()
        self.fn = fn
        self.signals = WorkerSignals()
        self.cancel = threading.Event()

    def run(self):
        try:
            self.signals.done.emit(self.fn(self.cancel, self.signals.progress.emit))
        except Cancelled as error:
            self.signals.error.emit(str(error))
        except Exception as error:
            logging.exception('Sound Studio operation failed')
            self.signals.error.emit(str(error))


class SoundFileList(QListWidget):
    orderAboutToChange=Signal()
    orderChanged=Signal()

    def __init__(self):
        super().__init__()
        # Capture a local reorder gesture instead of an OS file drop. The mouse
        # stays captured outside the list/window, where Qt's drop target ended.
        self.setDragDropMode(QAbstractItemView.DragDropMode.NoDragDrop)
        self.drag_path=None;self.drag_active=False;self.drop_row=None;self.drag_position=QPoint()
        self.drag_scroll=QTimer(self);self.drag_scroll.setInterval(35)
        self.drag_scroll.timeout.connect(self.scroll_drag)

    def paths(self):
        return [self.item(i).data(Qt.ItemDataRole.UserRole) for i in range(self.count())]

    def mousePressEvent(self,event):
        super().mousePressEvent(event)
        if event.button()==Qt.MouseButton.LeftButton:
            item=self.itemAt(event.position().toPoint())
            self.drag_path=item.data(Qt.ItemDataRole.UserRole) if item else None
            self.drag_origin=event.position().toPoint()

    def mouseMoveEvent(self,event):
        position=event.position().toPoint()
        if self.drag_path and event.buttons() & Qt.MouseButton.LeftButton:
            if not self.drag_active and (position-self.drag_origin).manhattanLength()>=QApplication.startDragDistance():
                self.drag_active=True;self.viewport().grabMouse()
                self.viewport().setCursor(Qt.CursorShape.ClosedHandCursor);self.drag_scroll.start()
            if self.drag_active:
                self.update_drop_position(position);event.accept();return
        super().mouseMoveEvent(event)

    def update_drop_position(self,position):
        self.drag_position=position
        # Horizontal aim is deliberately irrelevant. Outside the window still
        # means first/last; within a row its upper/lower half chooses the gap.
        if position.y()<0:
            self.drop_row=0;self.scrollToTop()
        elif position.y()>=self.viewport().height():
            self.drop_row=self.count();self.scrollToBottom()
        else:
            index=self.indexAt(QPoint(self.viewport().width()//2,position.y()))
            if index.isValid():
                rect=self.visualRect(index)
                self.drop_row=index.row()+int(position.y()>=rect.center().y())
            else:self.drop_row=self.count()
        self.viewport().update()

    def scroll_drag(self):
        if not self.drag_active:return
        bar=self.verticalScrollBar();y=self.drag_position.y();height=self.viewport().height()
        direction=-1 if 0<=y<32 else (1 if height-32<y<height else 0)
        if direction:
            bar.setValue(bar.value()+direction*max(1,bar.singleStep()))
            self.update_drop_position(self.drag_position)

    def finish_drag(self,commit=False):
        path,row=self.drag_path,self.drop_row
        self.drag_scroll.stop();self.drag_path=None;self.drag_active=False;self.drop_row=None
        if QWidget.mouseGrabber() is self.viewport():self.viewport().releaseMouse()
        self.viewport().unsetCursor();self.viewport().update()
        if commit and path in self.paths() and row is not None:
            source=self.paths().index(path)
            if row not in (source,source+1):
                self.orderAboutToChange.emit()
                if self.model().moveRows(QModelIndex(),source,1,QModelIndex(),row):self.orderChanged.emit()

    def mouseReleaseEvent(self,event):
        if event.button()==Qt.MouseButton.LeftButton and self.drag_active:
            self.update_drop_position(event.position().toPoint());self.finish_drag(commit=True)
            event.accept();return
        self.drag_path=None;super().mouseReleaseEvent(event)

    def keyPressEvent(self,event):
        if event.key()==Qt.Key.Key_Escape and self.drag_active:
            self.finish_drag();event.accept();return
        super().keyPressEvent(event)

    def hideEvent(self,event):
        self.finish_drag();super().hideEvent(event)

    def focusOutEvent(self,event):
        if self.drag_active:self.finish_drag()
        super().focusOutEvent(event)

    def paintEvent(self,event):
        super().paintEvent(event)
        if self.drag_active and self.drop_row is not None:
            rect=self.visualItemRect(self.item(min(self.drop_row,self.count()-1)))
            y=rect.bottom()+1 if self.drop_row==self.count() else rect.top()
            y=max(3,min(self.viewport().height()-4,y))
            painter=QPainter(self.viewport());painter.setPen(QPen(QColor('#e0e6f0'),3))
            painter.drawLine(5,y,self.viewport().width()-6,y)


class FolderPane(QFrame):
    chosen = Signal(object)
    recycleRequested=Signal(object)
    directoryChanged = Signal()
    orderAboutToChange=Signal()
    orderChanged=Signal()
    orderError=Signal(str)

    def __init__(self, title, folder, output=False, order_path=None):
        super().__init__()
        self.setObjectName('panel')
        self.folder = Path(folder)
        self.output = output
        self.order_path=Path(order_path) if order_path else None
        self.files = []
        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 16, 14, 14)
        layout.setSpacing(11)
        layout.addWidget(label(title, 'section'))
        self.path_label = label('', 'muted')
        self.path_label.setWordWrap(True)
        self.path_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        layout.addWidget(self.path_label)
        row = QHBoxLayout()
        row.addWidget(button('Choose folder', self.choose))
        reveal = button('↗', self.reveal)
        reveal.setFixedWidth(36)
        row.addWidget(reveal)
        layout.addLayout(row)
        self.search = QLineEdit()
        self.search.setPlaceholderText('Filter sounds…')
        self.search.textChanged.connect(self.filter)
        layout.addWidget(self.search)
        row = QHBoxLayout()
        self.recursive = QCheckBox('Subfolders')
        self.recursive.setChecked(not output)
        self.recursive.toggled.connect(self.refresh)
        row.addWidget(self.recursive)
        row.addStretch()
        refresh = button('↻', self.refresh)
        refresh.setFixedWidth(36)
        row.addWidget(refresh)
        layout.addLayout(row)
        self.list = SoundFileList()
        self.list.setMinimumWidth(165)
        self.list.setTextElideMode(Qt.TextElideMode.ElideMiddle)
        self.list.itemDoubleClicked.connect(self.activate)
        self.list.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.list.customContextMenuRequested.connect(self.show_file_menu)
        self.list.orderAboutToChange.connect(self.orderAboutToChange)
        self.list.orderChanged.connect(self.save_order)
        layout.addWidget(self.list, 1)
        self.count = label('', 'muted')
        layout.addWidget(self.count)
        note = label('Double-click to play and edit.\nDrag sounds to reorder.', 'muted')
        note.setWordWrap(True)
        layout.addWidget(note)
        self.refresh()

    def activate(self, item):
        if item:
            self.chosen.emit(Path(item.data(Qt.ItemDataRole.UserRole)))

    def show_file_menu(self,position):
        item=self.list.itemAt(position)
        if item is None:return
        self.list.setCurrentItem(item)
        path=Path(item.data(Qt.ItemDataRole.UserRole))
        menu=QMenu(self.list);self.context_menu=menu
        action=menu.addAction('Delete → Recycle Bin')
        action.triggered.connect(lambda checked=False:self.recycleRequested.emit(path))
        menu.aboutToHide.connect(menu.deleteLater)
        menu.popup(self.list.viewport().mapToGlobal(position))

    def choose(self):
        selected = QFileDialog.getExistingDirectory(self, 'Choose WAV folder', str(self.folder))
        if selected:
            self.folder = Path(selected)
            self.refresh()
            self.directoryChanged.emit()

    def reveal(self):
        if self.folder.exists():
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.folder)))

    def read_orders(self):
        try:
            data=json.loads(self.order_path.read_text(encoding='utf-8')) if self.order_path else {}
            return data if isinstance(data,dict) else {}
        except (OSError,ValueError):return {}

    def order_key(self):return str(self.folder.resolve()).casefold()

    def write_orders(self,orders):
        if self.order_path:atomic_json(self.order_path,orders)

    def save_order(self):
        visible=[Path(p) for p in self.list.paths()];selected=set(visible);iterator=iter(visible)
        # Reorder only visible slots: hidden/filter-excluded files keep theirs.
        ordered=[next(iterator) if p in selected else p for p in self.files]
        orders=self.read_orders();key=self.order_key()
        # Retain hidden subfolder entries too when Subfolders is switched off.
        relative=[str(p.relative_to(self.folder)) for p in ordered]
        previous=orders.get(key,[]);known=set(relative);remaining=iter(relative)
        merged=[next(remaining) if name in known else name for name in previous]
        merged.extend(remaining);orders[key]=merged
        try:self.write_orders(orders)
        except OSError as error:
            self.filter();self.orderError.emit('Could not save sound order: '+str(error));return
        self.files=ordered;self.orderChanged.emit()

    def rename_order(self,old,new):
        orders=self.read_orders();changed=False
        for root,names in orders.items():
            try:a=str(old.relative_to(Path(root)));b=str(new.relative_to(Path(root)))
            except ValueError:continue
            if a in names:names[names.index(a)]=b;changed=True
        if changed:self.write_orders(orders)

    def refresh(self):
        self.show_path()
        try:
            iterator = self.folder.rglob('*') if self.recursive.isChecked() else self.folder.iterdir()
            def creation_order(path):
                info = path.stat()
                # Python 3.10 on Windows exposes creation time as st_ctime;
                # newer Python versions expose it explicitly as st_birthtime.
                created = getattr(info, 'st_birthtime_ns', info.st_ctime_ns)
                return created, str(path.relative_to(self.folder)).casefold()
            self.files = sorted((p for p in iterator if p.suffix.lower() == '.wav' and p.is_file()),
                                key=creation_order)
            order=self.read_orders().get(self.order_key(),[])
            rank={str(name).casefold():i for i,name in enumerate(order)}
            self.files.sort(key=lambda p:rank.get(str(p.relative_to(self.folder)).casefold(),len(rank)))
            self.filter()
        except OSError as error:
            self.files = []
            self.filter()
            self.count.setText('Folder unavailable')

    def show_path(self):
        self.path_label.setWordWrap(False)
        width=max(100,self.path_label.width())
        parent=self.path_label.fontMetrics().elidedText(str(self.folder.parent),Qt.TextElideMode.ElideMiddle,width)
        self.path_label.setText((self.folder.name or str(self.folder))+'\n'+parent)

    def resizeEvent(self,event):
        super().resizeEvent(event)
        if hasattr(self,'path_label'):
            self.show_path()

    def filter(self):
        previous = self.list.currentItem()
        selected = previous.data(Qt.ItemDataRole.UserRole) if previous else None
        self.list.blockSignals(True)
        self.list.clear()
        query = self.search.text().casefold()
        visible = 0
        for path in self.files:
            name = str(path.relative_to(self.folder))
            if query in name.casefold():
                item = QListWidgetItem(name)
                item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsDropEnabled)
                item.setData(Qt.ItemDataRole.UserRole, str(path))
                self.list.addItem(item)
                visible += 1
                if str(path) == selected:
                    self.list.setCurrentItem(item)
        self.list.blockSignals(False)
        self.count.setText(f'{visible} WAV'+('s' if visible != 1 else '') + (' · folder empty' if not self.files else ''))


class Studio(QMainWindow):
    def __init__(self, state_dir=DATA_DIR, source=None, target=None):
        super().__init__()
        self.state_dir = Path(state_dir)
        self.state_dir.mkdir(parents=True, exist_ok=True)
        self.audio = None
        self.result = None
        self.result_settings = None
        self.busy = False
        self.resetting = False
        self.worker = None
        self.pool = QThreadPool(self)
        self.pool.setMaxThreadCount(1)
        self.player = Player()
        self.controls = {}
        self.play_mode = None
        self.requested_audition = None
        self.play_start = 0
        self.closing = False
        self.restart_session = None
        self.refresh_pending = False
        self.refresh_session_path = None
        from hot_reload import fingerprints
        self.code_fingerprints = fingerprints()
        state = {}
        try:
            state = json.loads((self.state_dir/'preferences.json').read_text(encoding='utf-8'))
        except (OSError, ValueError):
            pass
        self.setWindowTitle('Prophecy Sound Studio')
        self.setWindowIcon(QIcon(str(HERE/'icon.ico')))
        self.resize(1520, 920)
        self.setMinimumSize(1280, 700)
        self.setAcceptDrops(True)
        from studio_layout import build
        build(self, state, source, target, label, button, panel, Control, FolderPane, StatusLabel)
        self.revision = 0
        self.render_cache = RenderCache()
        self.live_worker = None
        self.live_timer = QTimer(self)
        self.live_timer.setSingleShot(True)
        self.live_timer.setInterval(25)
        self.live_timer.timeout.connect(self.refresh_live)
        self.timer = QTimer(self)
        self.timer.setInterval(33)
        self.timer.timeout.connect(self.playback_tick)
        self.identity_timer = QTimer(self)
        self.identity_timer.setSingleShot(True)
        self.identity_timer.timeout.connect(self.record_identity)
        self.identity_timer.start(200)
        self.generate_shortcut = QShortcut(QKeySequence('Ctrl+Return'), self)
        self.generate_shortcut.activated.connect(self.generate)
        self.reset_controls()
        self.update_enabled()
        QApplication.instance().installEventFilter(self)
        self.refresh_timer=QTimer(self)
        self.refresh_timer.setInterval(25)
        self.refresh_timer.timeout.connect(self.finish_refresh)
        self.ensure_history()

    def ensure_history(self):
        from studio_history import StudioHistory
        if not hasattr(self,'history'):self.history=StudioHistory(self)
        else:
            self.history.__class__=StudioHistory
            self.history.timer.timeout.disconnect();self.history.timer.timeout.connect(self.history.flush)
        if not hasattr(self,'replace_timer'):
            self.replace_timer=QTimer(self);self.replace_timer.setInterval(750)
        else:self.replace_timer.timeout.disconnect()
        self.replace_timer.timeout.connect(self.update_replace);self.replace_timer.start()
        self.update_replace()

        if (self.state_dir/'external-rename.json').exists():
            def adopt():
                try:
                    from saved_rename import adopt_renames
                    adopt_renames(self)
                except Exception as error:self.show_error(str(error))
            QTimer.singleShot(0,adopt)

    def history_changed(self,*args):
        if hasattr(self,'history'):self.history.touch()

    def undo_change(self):
        if not hasattr(self,'history'):self.ensure_history()
        self.history.undo()

    def update_replace(self,*args):
        if not hasattr(self,'replace_button'):return
        try:path=self.target.folder/(output_stem(self.output_name.text())+'.wav')
        except ValueError:path=None
        self.replace_button.setEnabled(bool(self.audio is not None and not self.busy and path is not None and path.is_file() and not path.is_symlink()))

    def eq_wheel(self,index,event):
        delta=event.angleDelta().y()/120 if event.angleDelta().y() else event.pixelDelta().y()/60
        self.eq_widths[index].setValue(float(np.clip(self.eq_widths[index].value()+delta*.1,.2,8)))
        event.accept()

    def add_control(self, layout, row, column, key, *args):
        control = Control(*args)
        self.controls[key] = control
        control.changed.connect(self.edited)
        if row is None:
            layout.addWidget(control)
        else:
            layout.addWidget(control, row, column)

    def current_settings(self):
        v = {key: control.value() for key, control in self.controls.items()}
        v['speed'] /= 100
        for key in ('reverb', 'room', 'polish', 'compression', 'beautify'):
            v[key] /= 100
        if self.audio and abs(v['end']-self.audio.duration) <= .0011:
            v['end'] = self.audio.duration
        return Settings(**v, **self.creative.values(), pitch=self.pitch_spin.value(), eq=tuple(w.value() for w in self.eq_spins),
                        eq_frequencies=tuple(w.value() for w in self.eq_freqs), eq_q=tuple(w.value() for w in self.eq_widths),
                        normalize=self.normalize.isChecked(), normalize_db=self.normalize_target.value(),
                        protect=self.protect.isChecked(), auto_protect=True, sample_rate=48000,
                        subtype='PCM_16', channels='Mono',
                        clean=self.clean_button.isChecked(),clean_amount=self.clean_spin.value()/100,
                        clean_mode=self.clean_mode.currentData(),clean_profile=self.clean_profile,clean_gate_db=self.clean_gate_spin.value(),
                        reverse=self.reverse.isChecked(), formants=self.formants.isChecked())

    def reset_controls(self,preserve_loop=False,preserve_name=False):
        loop=self.loop.isChecked()
        self.clean_profile=None
        self.requested_audition=None
        self.resetting = True
        self.wave.reset_navigation()
        defaults = Settings()
        for key, control in self.controls.items():
            value = getattr(defaults, key)
            if key in ('fade_in_ms','fade_out_ms'):value=20
            if key in ('speed', 'reverb', 'room', 'polish', 'compression', 'beautify'):
                value *= 100
            if key in ('start', 'end'):
                duration = self.audio.duration if self.audio else 1
                control.set_max(duration)
                value = duration if key == 'end' else 0
                control.default=value
            control.set_value(value)
        for spin in self.eq_spins:
            spin.setValue(0)
        for spin,value in zip(self.eq_freqs,defaults.eq_frequencies):
            spin.setRange(20,min(20000,self.audio.rate*.45) if self.audio else 20000)
            spin.setValue(min(value,spin.maximum()))
        for spin in self.eq_widths:
            spin.setValue(.85)
        self.pitch_spin.setValue(0)
        self.clean_button.setChecked(False);self.clean_spin.setValue(100)
        self.clean_gate_spin.setValue(0)
        self.clean_mode.setCurrentIndex(self.clean_mode.findData('voice'))
        self.reverse.setChecked(False)
        self.formants.setChecked(False)
        self.protect.setChecked(False)
        self.normalize.setChecked(False)
        self.normalize_target.setValue(-3)
        self.loop.setChecked(loop if preserve_loop else True)
        self.creative.reset()
        if not preserve_name:self.output_name.setText(self.audio.path.stem if self.audio else '')
        self.resetting = False
        self.edited()

    def reset_all(self):
        if self.busy:return
        self.cancel_live()
        self.creative.clear_workspace()
        self.reset_controls()
        self.status.setText('Everything reset. Ready for a new edit.')

    def reset_eq_band(self,index):
        self.graph_band_changed(index,min(Settings().eq_frequencies[index],self.eq_freqs[index].maximum()),0,.85)

    def clean_toggled(self,enabled):
        self.clean_button.setText('Clean ON' if enabled else 'Clean')
        if not enabled:self.clean_spinner.set_running(False)
        self.clean_controls.setVisible(enabled);self.metadata.setVisible(not enabled)
        self.clean_gate.setVisible(enabled and self.clean_mode.currentData()=='hiss')
        if not enabled and not self.resetting:self.cancel_live()
        self.edited()

    def render_progress(self,message):
        self.status.setText(message)
        self.clean_spinner.set_running(self.clean_button.isChecked() and
                                       ('Clear' in message or 'Cleaning' in message) and 'ready' not in message)

    def learn_noise(self):
        if not self.audio:return
        s=self.current_settings()
        if trim_duration(s,self.audio.duration)<.1:
            self.status.set_problem('Select at least 0.1 seconds of background noise alone.');return
        self.clean_profile=(s.start,s.end)
        self.edited()
        self.status.setText('Noise learned from IN → OUT. Now set the trim to the sound you want to keep.')

    def auto_noise(self):
        self.clean_profile=None;self.edited()
        self.status.setText('Clean will learn from a quiet gap automatically.')

    def edited(self, *args):
        if self.resetting:
            return
        self.history_changed()
        self.result = None
        self.result_settings = None
        self.status.clear_problem()
        self.status.setText('Updating processed audio…' if self.audio else 'Choose a WAV to begin.')
        self.normalize_target.setEnabled(self.normalize.isChecked())
        voice=self.clean_mode.currentData()=='voice'
        self.clean_gate.setVisible(self.clean_button.isChecked() and self.clean_mode.currentData()=='hiss')
        self.clean_learn.setEnabled(not voice);self.clean_auto.setEnabled(not voice and self.clean_profile is not None)
        self.clean_learn.setVisible(not voice and self.clean_profile is None)
        self.clean_auto.setVisible(not voice and self.clean_profile is not None)
        if self.audio:
            s = self.current_settings()
            if self.play_mode=='original':self.update_original_trim()
            self.wave.set_trim(s.start,s.end)
            self.wave.settings = s
            self.wave.pending = True
            self.wave.update()
            duration=trim_duration(s,self.audio.duration)
            self.trim_info.setText(('Wrap: IN → file end → file start → OUT · ' if s.end<=s.start else '')+
                                  f'Kept {duration:.3f}s → {duration/s.speed:.3f}s at this speed, before grains / reverb')
            for freq,slider,band in zip(s.eq_frequencies,self.eq_sliders,self.eq_labels):
                color=frequency_color(freq).name()
                if slider.property('band_color') != color:
                    slider.setProperty('band_color',color)
                    slider.setStyleSheet(f'QSlider::sub-page:horizontal {{background:{color};}} QSlider::handle:horizontal {{background:{color};}}')
                    band.setStyleSheet(f'color:{color};font-weight:700;')
            self.revision += 1
            # Throttle, do not debounce: dragging must never postpone audio until release.
            if not self.live_worker and not self.live_timer.isActive():
                self.live_timer.start(25)

    def graph_band_changed(self,index,frequency,gain,q):
        self.resetting=True
        self.eq_freqs[index].setValue(frequency)
        self.eq_spins[index].setValue(gain)
        self.eq_widths[index].setValue(q)
        self.resetting=False
        self.edited()

    def toggle_folders(self):
        show=not self.source.isVisible()
        self.source.setVisible(show)
        self.target.setVisible(show)
        self.creative.adapt_layout()

    def resizeEvent(self,event):
        super().resizeEvent(event)
        if hasattr(self,'creative'):self.creative.adapt_layout()

    def refresh_live(self):
        if not self.audio or self.busy or self.closing or self.refresh_pending:
            return
        if self.live_worker:
            return
        s,audio,revision=self.current_settings(),self.audio,self.revision
        if self.result is not None and self.result_settings==s:
            return

        def work(cancel,progress):
            result=render(audio,s,cancel,progress,allow_clipping_preview=True,cache=self.render_cache)
            # Audio does not wait for the whole-file display analysis.
            worker.signals.ready.emit(result)
            display=analyze(result[0],result[1])
            return result,display

        worker=Worker(work)
        self.live_worker=worker
        self.clean_spinner.set_running(s.clean and s.clean_amount>0)

        def ready(result):
            self.clean_spinner.set_running(False)
            if self.audio is audio and not self.busy and not self.closing:
                self.accept_result(result,s,update_display=False)
                self.wave.settings=self.current_settings()
                self.wave.pending=True
                self.wave.update()

        def done(value):
            self.clean_spinner.set_running(False)
            self.live_worker=None
            if self.closing:
                self.close();return
            if self.audio is audio and not self.busy:
                self.wave.set_result(value[1],s,value[0][0],value[0][1])
                if revision!=self.revision:
                    # Use completed audio while catching up, without rolling controls/curve back.
                    self.wave.settings=self.current_settings()
                    self.wave.pending=True
                    self.live_timer.start(0)
            else:
                self.live_timer.start(0)

        def error(message):
            self.clean_spinner.set_running(False)
            self.live_worker=None
            if self.closing:
                self.close();return
            if revision!=self.revision or message.startswith('Cancelled'):
                self.live_timer.start(0)
                return
            if not self.busy:
                self.wave.pending=False
                self.wave.processed=None
                self.wave.update()
                self.status.set_problem(message,'error')

        worker.signals.ready.connect(ready)
        worker.signals.done.connect(done)
        worker.signals.error.connect(error)
        worker.signals.progress.connect(lambda message:self.render_progress(message)
                                        if self.audio is audio and self.live_worker is worker
                                        and not worker.cancel.is_set() and not self.busy else None)
        self.pool.start(worker)

    def cancel_live(self):
        self.clean_spinner.set_running(False)
        self.live_timer.stop()
        self.revision+=1
        if self.live_worker:
            self.live_worker.cancel.set()

    def wave_trim(self, start, end):
        self.resetting = True
        self.controls['start'].set_value(start)
        self.controls['end'].set_value(end)
        self.resetting = False
        self.edited()

    def update_enabled(self):
        available = self.audio is not None and not self.busy
        self.editor.setEnabled(available)
        self.wave_panel.setEnabled(available)
        self.export_panel.setEnabled(available)
        self.details.setEnabled(available)
        self.source.setEnabled(not self.busy)
        self.target.setEnabled(not self.busy)
        self.creative.crossfade_button.setEnabled(not self.busy)
        self.reset_button.setEnabled(not self.busy)
        self.creative.sequence_panel.setEnabled(not self.busy)
        self.creative.grain_panel.setEnabled(available)
        self.creative.granular_button.setEnabled(available)
        self.generate_shortcut.setEnabled(available)
        self.progress.setVisible(self.busy)
        self.cancel_button.setVisible(self.busy)
        self.update_replace()

    def job(self, fn, done, stop_playback=True):
        if self.busy:
            return
        if stop_playback:self.stop()
        self.cancel_live()
        self.busy = True
        self.update_enabled()
        worker = Worker(fn)
        self.worker = worker

        def completed(value):
            self.clean_spinner.set_running(False)
            self.busy = False
            self.worker = None
            self.update_enabled()
            if self.closing:
                self.close()
                return
            try:
                done(value)
            except Exception as error:
                logging.exception('UI result failed')
                self.show_error(str(error))
            self.history_changed()
            if hasattr(self,'history') and self.history.pending_undo:
                self.history.pending_undo=False;QTimer.singleShot(0,self.undo_change)

        def failed(message):
            if hasattr(self,'history'):self.history.pending_undo=False
            self.clean_spinner.set_running(False)
            self.busy = False
            self.worker = None
            self.update_enabled()
            if self.closing:
                self.close()
                return
            self.show_error(message)

        worker.signals.done.connect(completed)
        worker.signals.error.connect(failed)
        worker.signals.progress.connect(self.render_progress)
        self.pool.start(worker)

    def cancel_job(self):
        if self.worker:
            self.worker.cancel.set()
            self.status.setText('Cancelling…')

    def show_error(self, message):
        if message.startswith('Cancelled'):self.status.setText(message)
        else:self.status.set_problem(message,'error')

    def load(self, path, session=None, autoplay=False):
        if self.busy:
            return
        self.status.setText(f'Loading {Path(path).name}…')

        def loaded(value):
            audio,analysis=value
            self.install_audio(audio,analysis,session)
            if autoplay:
                self.start_audition('processed')

        def read(cancel,progress):
            audio=load_audio(path,cancel)
            return audio,analyze(audio.samples,audio.rate)
        self.job(read,loaded)

    def install_audio(self,audio,analysis,session=None):
        preserve_name=self.audio is not None or bool(self.output_name.text())
        self.audio=audio
        self.clip_title.setText('Stitched sequence' if audio.assembly else audio.path.name)
        self.metadata.setText(('Sequence: ' if audio.assembly else 'Source: ')+f'{audio.duration:.2f}s  ·  {audio.rate/1000:g}kHz  ·  '+
                              ('Mono' if audio.samples.shape[1]==1 else 'Stereo'))
        self.wave.set_audio(audio.samples,audio.rate,analysis)
        self.wave.sequence_markers=audio.assembly['markers'] if audio.assembly else []
        self.reset_controls(preserve_loop=True,preserve_name=preserve_name)
        if session:self.restore_edit(session)
        self.update_enabled()
        self.status.setText('App refreshed. Your edit is restored.' if session else f'Loaded {audio.path.name}. All sound controls reset to defaults.')

    def delete_sound(self,path,compact=None):
        if self.busy:return
        if not hasattr(self,'history'):self.ensure_history()
        self.history.flush();path=Path(path).absolute()
        if compact is None:compact=path.resolve().is_relative_to(self.target.folder.resolve())
        compact=compact and path.resolve().is_relative_to(self.target.folder.resolve())
        def work(cancel,progress):
            from studio_history import recycle_with_undo
            progress('Moving '+path.name+' to Recycle Bin…')
            return recycle_with_undo(path,self.state_dir/'undo-files',cancel,renumber=compact)
        def done(change):
            c=self.creative
            shifts=dict(getattr(change,'renames',[]))
            if shifts:
                # Apply the entire name map once, not successive substitutions
                # that could move a later clip through several earlier slots.
                orders=self.source.read_orders()
                for root,names in orders.items():
                    base=Path(root)
                    orders[root]=[str(shifts.get(base/name,base/name).relative_to(base))
                                  for name in names if base/name!=path]
                try:self.source.write_orders(orders)
                except Exception:
                    change.restore_before();change.discard();raise
            def uses(audio):
                return audio is not None and (audio.path.resolve()==path.resolve() or any(Path(p).resolve()==path.resolve() for p,_ in audio.sources))
            c.items=[item for item in c.items if not uses(item['audio'])]
            if uses(c.edit_audio):c.edit_audio=None;c.edit_session=None
            if uses(self.audio):
                self.stop();c.empty_sequence();self.reset_controls(preserve_loop=True)
            if shifts:
                seen=set()
                for audio in [self.audio,c.edit_audio]+[item['audio'] for item in c.items]:
                    if audio is None or id(audio) in seen:continue
                    seen.add(id(audio))
                    audio.path=shifts.get(audio.path,audio.path)
                    audio.sources=tuple((str(shifts.get(Path(p),Path(p))),digest) for p,digest in audio.sources)
                    if audio.assembly:
                        for entry in audio.assembly['clips']:
                            entry['path']=str(shifts.get(Path(entry['path']),Path(entry['path'])))
                names={old.stem:new.stem for old,new in shifts.items()}
                if self.output_name.text() in names:self.output_name.setText(names[self.output_name.text()])
                if c.edit_session and c.edit_session.get('output_name') in names:
                    c.edit_session={**c.edit_session,'output_name':names[c.edit_session['output_name']]}
                if self.audio and not self.audio.assembly:self.clip_title.setText(self.audio.path.name)
            c.refresh_list(c.sequence.currentRow())
            self.source.refresh();self.target.refresh();self.update_enabled()
            self.history.file_done(change,'deletion of '+path.name)
            detail=f' · Renumbered {len(shifts)} later sounds' if shifts else ''
            self.status.setText(f'Moved {path.name} to Recycle Bin{detail} · Ctrl+Z to restore.')
        self.job(work,done,stop_playback=False)

    def play_processed_at(self, seconds):
        if self.play_mode:
            self.player.seek(seconds)
            self.playback_tick()
        else:
            self.start_selected(seconds=seconds)

    def start_selected(self, seconds=0, paused=False):
        if self.audio and not self.busy:
            if self.result is not None:
                self.play_data(self.result[0],self.result[1],'processed',seconds=seconds,paused=paused)

    def play_original(self):
        self.start_audition('original')

    def play_edit(self):
        self.start_audition('processed')

    def loop_clicked(self,enabled):
        # Only an explicit user toggle starts audio; restoring Loop during a
        # load, undo, reset or hot refresh must not start playback accidentally.
        if not enabled or not self.audio or self.busy or self.resetting:return
        if self.play_mode:
            if self.player.paused:self.toggle_play()
        else:self.start_audition('processed')

    def original_settings(self):
        s=self.current_settings()
        return Settings(start=s.start,end=s.end)

    def update_original_trim(self):
        settings=self.original_settings();timeline=self.wave.timeline(settings=settings)
        if self.player.mapping_key(self.player.timeline)==self.player.mapping_key(timeline):return
        samples=trim_samples(self.audio,settings)
        actual=self.player.replace_samples(samples,self.audio.rate,timeline=timeline,mode='original',preserve_source=True)
        self.wave.remember_render(actual,settings)

    def start_audition(self,mode):
        if not self.audio or self.busy:return
        if mode=='processed' and self.result is None:
            self.requested_audition=mode;self.live_timer.start()
            self.status.setText('Preparing edited playback…');return
        self.requested_audition=None
        if self.play_mode==mode:
            self.toggle_play();return
        settings=self.original_settings() if mode=='original' else self.result_settings
        samples,rate=(trim_samples(self.audio,settings),self.audio.rate) if mode=='original' else self.result[:2]
        timeline=self.wave.timeline(settings=settings)
        if self.play_mode:
            actual=self.player.replace_samples(samples,rate,timeline=timeline,mode=mode,preserve_source=True)
            self.wave.remember_render(actual,settings)
            if self.player.paused:self.player.resume()
            self.play_mode,self.play_start=mode,0
            self.sync_transport();self.playback_tick()
        else:
            self.play_data(samples,rate,mode)

    def play_data(self, data, rate, mode, start=0, seconds=0, paused=False):
        if not len(data):
            return
        try:
            if mode == 'processed' and self.result and self.result[2].get('export_blocked'):
                self.status.setText(self.result[2]['export_blocked'])
                return
            settings=self.original_settings() if mode=='original' else (self.result_settings or self.current_settings())
            self.wave.remember_render(data,settings)
            self.player.play(data,rate,seconds,paused,self.wave.timeline(settings=settings),mode)
            self.play_mode, self.play_start = mode, start
            self.sync_transport()
            self.playback_tick()
        except Exception as error:
            self.stop()
            self.show_error('Audio device could not play this format. Check the Windows output device.\n'+str(error))

    def sync_transport(self):
        paused = self.player.paused
        if self.play_mode and not paused:
            self.timer.start()
        else:
            self.timer.stop()
        for control,mode in ((self.play_button,'processed'),(self.play_original_button,'original')):
            playing=self.play_mode==mode and not paused
            control.setProperty('playing',playing);control.setIcon(control.transport_icons[playing])
        if self.play_mode:
            self.status.setText(('Paused' if paused else 'Playing')+' '+self.play_mode+' · Space pause / resume · ← / → 0.25 s')

    def stop(self):
        self.player.stop()
        self.requested_audition=None
        self.play_mode = None
        if hasattr(self, 'timer'):
            self.timer.stop()
        if hasattr(self, 'wave'):
            self.wave.clear_playback()
            self.sync_transport()

    def toggle_play(self):
        if self.play_mode:
            if self.player.paused:
                self.player.resume()
            else:
                self.player.pause()
            self.sync_transport()
            self.playback_tick()
        elif not self.busy:
            self.preview()

    def seek_relative(self, delta):
        if self.play_mode:
            self.player.seek(self.player.position()+delta)
            self.playback_tick()
        else:
            self.start_selected(seconds=max(0,delta),paused=True)

    def owns_transport_input(self,watched):
        # Windows can deliver keyboard events to the native QWindow before
        # QWidget dispatch (including owned dialogs/popups). Intercept both.
        target=watched
        while target is not None:
            if target is self:return True
            target=target.parent()
        if isinstance(watched,QWindow):
            target=watched
            while target is not None:
                if target is self.windowHandle():return True
                target=target.transientParent()
        return False

    def eventFilter(self, watched, event):
        if event.type() == QEvent.Type.ToolTip:
            QToolTip.hideText()
            return True
        focus=QApplication.focusWidget()
        if isinstance(focus,(QLineEdit,QTextEdit,QPlainTextEdit,QAbstractSpinBox)) and self.owns_transport_input(focus):
            owner=focus.parentWidget() if isinstance(focus.parentWidget(),QAbstractSpinBox) else focus
            if (event.type()==QEvent.Type.MouseButtonPress and isinstance(watched,QWidget)
                    and self.owns_transport_input(watched) and watched is not owner and not owner.isAncestorOf(watched)):
                self.release_text_focus(focus)
            elif (event.type()==QEvent.Type.KeyPress and event.key() in (Qt.Key.Key_Return,Qt.Key.Key_Enter)
                    and self.owns_transport_input(watched)):
                # Let Return commit numeric values / run Generate before blurring.
                QTimer.singleShot(0,lambda editor=focus:self.release_text_focus(editor))
        if (event.type() in (QEvent.Type.ShortcutOverride,QEvent.Type.KeyPress,QEvent.Type.KeyRelease)
                and event.key()==Qt.Key.Key_Z and event.modifiers()==Qt.KeyboardModifier.ControlModifier
                and self.owns_transport_input(watched)):
            focus=QApplication.focusWidget()
            if isinstance(focus,(QLineEdit,QTextEdit,QPlainTextEdit)) and focus is not self.output_name:
                return False
            if event.type()==QEvent.Type.KeyPress and not event.isAutoRepeat():self.undo_change()
            event.accept();return True
        if (event.type()==QEvent.Type.MouseButtonPress and self.owns_transport_input(watched)
                and hasattr(self,'history') and self.history.timer.isActive()):self.history.flush()
        # Native-window events still belong to the focused editor. Let typing
        # and caret movement through before considering transport shortcuts.
        if (event.type() in (QEvent.Type.ShortcutOverride,QEvent.Type.KeyPress,QEvent.Type.KeyRelease)
                and event.key() in (Qt.Key.Key_Space,Qt.Key.Key_Left,Qt.Key.Key_Right)
                and self.owns_transport_input(watched)):
            focus=QApplication.focusWidget()
            if (isinstance(focus,(QLineEdit,QTextEdit,QPlainTextEdit,QAbstractSpinBox))
                    and focus.isEnabled() and not focus.isReadOnly() and self.owns_transport_input(focus)):
                if event.type()==QEvent.Type.ShortcutOverride:
                    event.accept();return True
                return False
            if event.type() == QEvent.Type.KeyPress:
                try:
                    if event.key() == Qt.Key.Key_Space:
                        if not event.isAutoRepeat():
                            self.toggle_play()
                    else:
                        self.seek_relative(-.25 if event.key() == Qt.Key.Key_Left else .25)
                except Exception as error:
                    self.stop()
                    self.show_error(str(error))
            event.accept()
            return True
        return super().eventFilter(watched,event)

    def release_text_focus(self,editor):
        try:
            if isinstance(editor,QAbstractSpinBox):editor.interpretText();editor.lineEdit().deselect()
            elif isinstance(editor,QLineEdit):editor.deselect()
            else:
                cursor=editor.textCursor();cursor.clearSelection();editor.setTextCursor(cursor)
            editor.clearFocus()
        except RuntimeError:pass  # An accepted rename dialog may already be deleted.

    def playback_tick(self):
        if self.player.finished:
            underflow = self.player.underflow
            self.stop()
            self.status.setText('Playback finished.' + (' The audio device reported an underrun.' if underflow else ''))
            return
        if self.play_mode:
            samples,rate,index,timeline,mode=self.player.snapshot_state()
            self.wave.show_playback(samples,rate,index,mode or self.play_mode,self.play_start,self.player.paused)

    def accept_result(self, result, settings, analysis=None, update_display=True):
        self.wave.remember_render(result[0],settings)
        self.result, self.result_settings = result, settings
        if update_display:
            self.wave.set_result(analysis if analysis is not None else analyze(result[0],result[1]),settings,result[0],result[1])
        if self.play_mode=='processed':
            if result[2].get('export_blocked'):
                self.status.setText('Current settings would clip; playing the last valid preview.')
            else:
                actual=self.player.replace_samples(result[0],result[1],timeline=self.wave.timeline(settings=settings),
                                                   mode='processed',preserve_source=True)
                self.wave.remember_render(actual,settings)
                self.play_mode,self.play_start = 'processed',0
                self.sync_transport()
                self.playback_tick()
        _, rate, metrics = result
        self.status.clear_problem()
        self.status.setText(f'{metrics["duration"]:.2f} s  ·  48 kHz / 16-bit / Mono  ·  Peak {metrics["peak_dbfs"]:.1f} dBFS')
        if settings.clean and settings.clean_amount:
            clean_name={'hiss':'Hiss + silent gaps','spectral':'Hiss reduction','voice':'Clear strong'}[settings.clean_mode]
            self.status.setText(f'{clean_name} {settings.clean_amount*100:g}%  ·  '+self.status.message)
            for note in metrics.get('notes',[]):
                if 'no reliable quiet gap' in note or 'silence gate bypassed' in note:self.status.set_problem(note)
        if metrics.get('export_blocked'):
            self.status.set_problem(metrics['export_blocked'],'error')
        elif metrics['protection_gain_db']:
            self.status.set_problem(f'Level reduced by {-metrics["protection_gain_db"]:.1f} dB to prevent clipping.')
        if self.requested_audition=='processed':self.start_audition('processed')

    def preview(self):
        if self.play_mode:
            self.toggle_play()
            return
        if not self.audio or self.busy:
            return
        s = self.current_settings()
        if self.result is not None and s == self.result_settings:
            self.play_data(self.result[0], self.result[1], 'processed')
            return
        audio = self.audio

        def done(result):
            self.accept_result(result, s)
            self.play_data(result[0], result[1], 'processed')

        self.job(lambda cancel, progress: render(audio, s, cancel, progress,allow_clipping_preview=True,cache=self.render_cache), done)

    def generate(self,replace_existing=False):
        if not self.audio or self.busy:
            return
        # An older in-place refresher installs this class without invoking its
        # constructor. Bootstrap the transaction handler before the first save.
        if not hasattr(self,'history'):self.ensure_history()
        self.history.flush()
        try:
            name = output_stem(self.output_name.text())
            if not replace_existing:generation_stem(name)
        except ValueError as error:
            self.show_error(str(error))
            return
        s, audio, target = self.current_settings(), self.audio, self.target.folder
        cached = self.result if s == self.result_settings else None

        def work(cancel, progress):
            from studio_history import export_with_undo
            result = cached if cached is not None else render(audio, s, cancel, progress,cache=self.render_cache)
            progress('Saving WAV and processing recipe…')
            destination,change=export_with_undo(audio,s,result,target,name,self.state_dir/'undo-files',cancel,
                                               replace_existing=replace_existing,versions=self.history.versions)
            return result, destination,change

        def done(value):
            result, destination,change = value
            self.accept_result(result, s)
            self.target.refresh()
            if not replace_existing and generation_stem(name)!=name:self.output_name.setText(destination.stem)
            for i in range(self.target.list.count()):
                item = self.target.list.item(i)
                if item.data(Qt.ItemDataRole.UserRole) == str(destination):
                    self.target.list.setCurrentItem(item)
                    self.target.list.scrollToItem(item)
                    break
            action='Replaced' if replace_existing else 'Saved'
            self.status.setText(f'{action} {destination.name} · Ctrl+Z to undo.')
            self.save_preferences()
            self.history.file_done(change,('replacement of ' if replace_existing else 'generation of ')+destination.name)
            self.update_replace()

        self.job(work, done,stop_playback=False)

    def save_preferences(self):
        atomic_json(self.state_dir/'preferences.json', {'source':str(self.source.folder), 'target':str(self.target.folder)})

    def record_identity(self):
        identity = {'pid':os.getpid(), 'hwnd':int(self.winId()), 'app_id':APP_ID, 'icon':str(HERE/'icon.ico')}
        if os.name == 'nt':
            value = ctypes.c_wchar_p()
            hr = ctypes.windll.shell32.GetCurrentProcessExplicitAppUserModelID(ctypes.byref(value))
            identity['process_identity_result'] = hr
            identity['actual_process_app_id'] = value.value
            ctypes.windll.ole32.CoTaskMemFree(value)
            send = ctypes.windll.user32.SendMessageW
            send.argtypes = [ctypes.c_void_p,ctypes.c_uint,ctypes.c_size_t,ctypes.c_ssize_t]
            send.restype = ctypes.c_ssize_t
            identity['small_icon_handle'] = send(int(self.winId()), 0x7F, 0, 0)
            identity['large_icon_handle'] = send(int(self.winId()), 0x7F, 1, 0)
        atomic_json(self.state_dir/'app-identity.json', identity)

    def dragEnterEvent(self, event):
        if not self.busy and event.mimeData().hasUrls():
            paths = [u.toLocalFile() for u in event.mimeData().urls()]
            if len(paths) == 1 and paths[0].lower().endswith('.wav'):
                event.acceptProposedAction()

    def dropEvent(self, event):
        self.load(Path(event.mimeData().urls()[0].toLocalFile()))

    def refresh_snapshot(self):
        session = {'source':str(self.source.folder),'target':str(self.target.folder),
                   'audio':str(self.audio.path) if self.audio else None,
                   'settings':asdict(self.current_settings()) if self.audio else None,
                   'output_name':self.output_name.text(),'loop':self.loop.isChecked(),
                   'play_original':self.play_mode=='original',
                   'folders_visible':self.source.isVisible(),
                   'folder_orders':self.source.read_orders(),
                   'size':[self.width(),self.height()],'maximized':self.isMaximized()}
        session.update(self.creative.session_fields())
        return session

    def refresh_app(self):
        if self.refresh_pending:return
        self.refresh_pending=True
        self.cancel_live()
        self.centralWidget().setEnabled(False)
        self.status.setText('Refreshing in place… waiting for current work.')
        # Allow exports/file loads to finish. Cancel only disposable previews.
        self.refresh_timer.start()

    def finish_refresh(self):
        if self.closing:
            self.refresh_timer.stop();return
        if self.busy or self.live_worker or self.pool.activeThreadCount():return
        self.refresh_timer.stop()
        self.live_timer.stop()
        session=self.refresh_snapshot()
        path = self.state_dir/'refresh-session.json'
        try:
            atomic_json(path,session)
            self.refresh_session_path=path
            from hot_reload import apply_refresh
            apply_refresh(self,session)
            # Rebind this timer too, so subsequent refreshes use the newest code.
            self.refresh_timer.timeout.disconnect();self.refresh_timer.timeout.connect(self.finish_refresh)
        except Exception as error:
            logging.exception('In-place refresh failed')
            self.refresh_pending=False
            self.centralWidget().setEnabled(True);self.update_enabled()
            self.show_error('Refresh failed; your current window and edit were kept. '+str(error))

    def restore_edit(self, session):
        settings = Settings(**session['settings'])
        self.resetting = True
        try:
            for key,control in self.controls.items():
                value = getattr(settings,key)
                if key=='end' and value is None:value=self.audio.duration
                if key in ('speed','reverb','room','polish','compression','beautify'):
                    value *= 100
                control.set_value(value)
            for widgets,values in ((self.eq_spins,settings.eq),(self.eq_freqs,settings.eq_frequencies),(self.eq_widths,settings.eq_q)):
                for widget,value in zip(widgets,values):
                    widget.setValue(value)
            self.pitch_spin.setValue(settings.pitch)
            self.clean_button.setChecked(settings.clean);self.clean_spin.setValue(round(settings.clean_amount*100))
            self.clean_gate_spin.setValue(settings.clean_gate_db)
            self.clean_profile=tuple(settings.clean_profile) if settings.clean_profile is not None else None
            self.clean_mode.setCurrentIndex(self.clean_mode.findData(settings.clean_mode))
            self.reverse.setChecked(settings.reverse)
            self.formants.setChecked(settings.formants)
            self.protect.setChecked(settings.protect)
            self.normalize.setChecked(settings.normalize)
            self.normalize_target.setValue(settings.normalize_db)
            self.loop.setChecked(session['loop'])
            self.output_name.setText(session['output_name'])
            self.creative.restore(settings)
            self.creative.restore_session(session)
        finally:
            self.resetting = False
        self.edited()

    def closeEvent(self, event):
        if hasattr(self,'replace_timer'):self.replace_timer.stop()
        if hasattr(self,'history'):self.history.timer.stop()
        self.refresh_timer.stop()
        self.refresh_pending=False
        self.live_timer.stop()
        if self.busy or self.live_worker:
            self.closing = True
            self.cancel_job()
            self.cancel_live()
            event.ignore()
            return
        self.stop()
        self.save_preferences()
        QApplication.instance().removeEventFilter(self)
        event.accept()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--state-dir', type=Path, default=DATA_DIR)
    parser.add_argument('--source', type=Path)
    parser.add_argument('--target', type=Path)
    parser.add_argument('--open', type=Path)
    parser.add_argument('--restore-session', type=Path)
    args = parser.parse_args()
    args.state_dir.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(filename=args.state_dir/'studio.log', level=logging.INFO,
                        format='%(asctime)s %(levelname)s %(message)s', encoding='utf-8')
    if os.name == 'nt':
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_ID)
    app = QApplication(sys.argv)
    app.setApplicationName('Prophecy Sound Studio')
    app.setOrganizationName('Prophecy')
    app.setStyle('Fusion')
    app.setStyleSheet(STYLE)
    app.setWindowIcon(QIcon(str(HERE/'icon.ico')))
    lock = QLockFile(str(args.state_dir/'studio.lock'))
    lock.setStaleLockTime(0)
    if not lock.tryLock(0):
        if os.name == 'nt':
            try:
                identity = json.loads((args.state_dir/'app-identity.json').read_text(encoding='utf-8'))
                hwnd = identity['hwnd']
                ctypes.windll.user32.ShowWindow(ctypes.c_void_p(hwnd), 9)
                ctypes.windll.user32.SetForegroundWindow(ctypes.c_void_p(hwnd))
            except (OSError, ValueError, KeyError):
                pass
        return 0
    # Only these two requested default folders are created; no source contents are modified.
    DEFAULT_SOURCE.mkdir(parents=True, exist_ok=True)
    DEFAULT_TARGET.mkdir(parents=True, exist_ok=True)
    session = None
    if args.restore_session:
        session = json.loads(args.restore_session.read_text(encoding='utf-8'))
        args.restore_session.unlink()
        args.source,args.target = session['source'],session['target']
    window = Studio(args.state_dir, args.source, args.target)
    screen = app.primaryScreen().availableGeometry()
    window.resize(min(1500, screen.width()-50), min(970, screen.height()-60))
    window.show()
    if session:
        width,height=session['size']
        window.resize(min(width,screen.width()),min(height,screen.height()))
        window.source.show()
        window.target.show()
        if session['maximized']:
            window.showMaximized()
        if session.get('sequence'):
            QTimer.singleShot(100,lambda:window.creative.restore_workspace(session))
        elif session['audio']:
            QTimer.singleShot(100,lambda:window.load(Path(session['audio']),session))
    elif args.open:
        QTimer.singleShot(100, lambda: window.load(args.open))
    result = app.exec()
    lock.unlock()
    if window.restart_session is not None:
        # Start only after releasing the single-instance lock, with a new interpreter.
        subprocess.Popen([sys.executable,str(HERE/'app.py'),'--state-dir',str(args.state_dir),
                          '--restore-session',str(window.restart_session)],cwd=str(HERE),
                         creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0)
    return result


if __name__ == '__main__':
    try:
        sys.exit(main())
    except Exception:
        logging.exception('Sound Studio startup failed')
        if os.name == 'nt':
            ctypes.windll.user32.MessageBoxW(None, traceback.format_exc()[-2500:], 'Sound Studio could not start', 0x10)
        raise
