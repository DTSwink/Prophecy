"""Compact studio layout: the audio canvas owns the workspace."""
from PySide6.QtCore import Qt,QTimer,QRectF,QSize,QPointF
from PySide6.QtGui import QIcon,QPainter,QPen,QColor,QPixmap,QPolygonF
from PySide6.QtWidgets import (QWidget,QFrame,QLabel,QVBoxLayout,QHBoxLayout,QGridLayout,
    QSlider,QDoubleSpinBox,QLineEdit,QComboBox,QCheckBox,QSplitter,QDialog,QScrollArea,
    QProgressBar,QSizePolicy,QSpinBox)
from audio_engine import HERE,Settings,DEFAULT_SOURCE,DEFAULT_TARGET,EQ_FREQUENCIES,EQ_CUT
from visual_audio import frequency_color
from envelope_display import EnvelopeDisplay


class LoadingRing(QWidget):
    """Reserve a small fixed slot so loading never shifts the title controls."""
    def __init__(self):
        super().__init__();self.setFixedSize(18,18);self.angle=0
        self.timer=QTimer(self);self.timer.setInterval(40);self.timer.timeout.connect(self.advance)
        self.setAccessibleName('Cleaning audio')

    def set_running(self,running):
        if running and not self.timer.isActive():self.timer.start()
        elif not running:self.timer.stop()
        self.update()

    def advance(self):
        self.angle=(self.angle+16)%360;self.update()

    def paintEvent(self,event):
        if not self.timer.isActive():return
        p=QPainter(self);p.setRenderHint(QPainter.RenderHint.Antialiasing)
        circle=QRectF(2,2,14,14)
        p.setPen(QPen(QColor('#626a74'),2));p.drawEllipse(circle)
        pen=QPen(QColor('#deeee9'),2);pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        p.setPen(pen);p.drawArc(circle,-self.angle*16,100*16)


def build(w,state,source,target,label,button,panel,Control,FolderPane,StatusLabel):
    root=QWidget();root.setObjectName('canvas');w.setCentralWidget(root)
    outer=QVBoxLayout(root);outer.setContentsMargins(14,10,14,8);outer.setSpacing(8)
    header=QHBoxLayout();header.setSpacing(10)
    icon=QLabel();icon.setPixmap(QIcon(str(HERE/'icon.ico')).pixmap(28,28));header.addWidget(icon)
    heading=label('Sound Studio','title');header.addWidget(heading)
    w.status=StatusLabel();header.addWidget(w.status,1)
    w.cancel_button=button('Cancel',w.cancel_job);w.cancel_button.hide();header.addWidget(w.cancel_button)
    w.progress=QProgressBar();w.progress.setRange(0,0);w.progress.setTextVisible(False)
    w.progress.setFixedWidth(60);w.progress.hide();header.addWidget(w.progress)
    w.reset_button=button('Reset all',w.reset_all,'resetAll');header.addWidget(w.reset_button)
    outer.addLayout(header)
    w.split=QSplitter(Qt.Orientation.Horizontal);w.split.setChildrenCollapsible(False)
    w.source=FolderPane('SOURCE',source or state.get('source',str(DEFAULT_SOURCE)),order_path=w.state_dir/'folder-order.json')
    w.target=FolderPane('SAVED MIXES',target or state.get('target',str(DEFAULT_TARGET)),True,order_path=w.state_dir/'folder-order.json')
    for pane in (w.source,w.target):
        pane.setMinimumWidth(170);pane.setMaximumWidth(360)
        pane.list.setMinimumWidth(130)
        pane.list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        pane.list.setTextElideMode(Qt.TextElideMode.ElideMiddle)
        pane.chosen.connect(lambda path:w.creative.choose_file(path,autoplay=True));pane.directoryChanged.connect(w.save_preferences)
        pane.directoryChanged.connect(w.history_changed);pane.directoryChanged.connect(w.update_replace)
        pane.orderAboutToChange.connect(lambda:w.history.flush() if hasattr(w,'history') else w.ensure_history())
        pane.orderChanged.connect(w.history_changed);pane.orderError.connect(w.show_error)
        pane.recycleRequested.connect(lambda path,pane=pane:w.delete_sound(path,compact=pane.output))
    w.split.addWidget(w.source)
    middle=QWidget();middle.setObjectName('canvas')
    main=QVBoxLayout(middle);main.setContentsMargins(0,0,0,0);main.setSpacing(6)
    # Single main surface; no stacked cards or hidden EQ tab.
    surface=QFrame();surface.setObjectName('surface')
    surface_layout=QVBoxLayout(surface);surface_layout.setContentsMargins(12,8,12,8);surface_layout.setSpacing(5)
    title_row=QGridLayout();title_row.setColumnStretch(0,1);title_row.setColumnStretch(2,1)
    w.clip_title=label('Choose a sound');w.clip_title.setObjectName('clipTitle')
    w.clip_title.setSizePolicy(QSizePolicy.Policy.Ignored,QSizePolicy.Policy.Preferred)
    title_row.addWidget(w.clip_title,0,0)
    clean_group=QWidget();clean_group_row=QHBoxLayout(clean_group)
    clean_group_row.setContentsMargins(0,0,0,0);clean_group_row.setSpacing(5)
    clean_group_row.addSpacing(18)
    w.clean_button=button('Clean',lambda:None,'clean');w.clean_button.setCheckable(True);w.clean_button.setFixedSize(82,30)
    clean_group_row.addWidget(w.clean_button)
    w.clean_spinner=LoadingRing();clean_group_row.addWidget(w.clean_spinner)
    title_row.addWidget(clean_group,0,1,Qt.AlignmentFlag.AlignCenter)
    info=QWidget();info.setSizePolicy(QSizePolicy.Policy.Ignored,QSizePolicy.Policy.Preferred)
    info_layout=QHBoxLayout(info);info_layout.setContentsMargins(0,0,0,0);info_layout.addStretch()
    w.metadata=label('WAV  /  LOCAL PROCESSING','muted');info_layout.addWidget(w.metadata)
    w.clean_controls=QWidget();clean_row=QHBoxLayout(w.clean_controls);clean_row.setContentsMargins(0,0,0,0);clean_row.setSpacing(5)
    w.clean_mode=QComboBox();w.clean_mode.setFixedWidth(102)
    for title,value in (('Hiss + gaps','hiss'),('Hiss only','spectral'),('Voice / Clear','voice')):w.clean_mode.addItem(title,value)
    w.clean_mode.currentIndexChanged.connect(w.edited);clean_row.addWidget(w.clean_mode)
    w.clean_learn=button('Learn noise',w.learn_noise);clean_row.addWidget(w.clean_learn)
    w.clean_auto=button('Use auto',w.auto_noise);w.clean_auto.setFixedWidth(80);clean_row.addWidget(w.clean_auto);w.clean_auto.hide()
    w.clean_amount=QSlider(Qt.Orientation.Horizontal);w.clean_amount.setRange(0,100);w.clean_amount.setValue(100)
    w.clean_amount.setFixedWidth(60);clean_row.addWidget(w.clean_amount)
    w.clean_spin=QSpinBox();w.clean_spin.setRange(0,100);w.clean_spin.setValue(100);w.clean_spin.setSuffix(' %')
    w.clean_spin.setFixedWidth(58);w.clean_spin.setKeyboardTracking(False);clean_row.addWidget(w.clean_spin)
    w.clean_reset=button('↺',lambda:w.clean_spin.setValue(100),'knobReset');clean_row.addWidget(w.clean_reset)
    w.clean_amount.valueChanged.connect(w.clean_spin.setValue);w.clean_spin.valueChanged.connect(w.clean_amount.setValue)
    w.clean_spin.valueChanged.connect(w.edited);w.clean_amount.mouseDoubleClickEvent=lambda event:w.clean_spin.setValue(100)
    info_layout.addWidget(w.clean_controls);w.clean_controls.hide();title_row.addWidget(info,0,2)
    w.clean_button.toggled.connect(w.clean_toggled)
    w.clean_gate=QWidget();gate_row=QHBoxLayout(w.clean_gate);gate_row.setContentsMargins(0,2,0,2)
    gate_row.setSpacing(5)
    threshold_label=label('Threshold');threshold_label.setFixedWidth(80);gate_row.addWidget(threshold_label)
    w.clean_gate_slider=QSlider(Qt.Orientation.Horizontal);w.clean_gate_slider.setRange(-48,48);w.clean_gate_slider.setFixedWidth(60)
    gate_row.addWidget(w.clean_gate_slider)
    w.clean_gate_spin=QDoubleSpinBox();w.clean_gate_spin.setRange(-24,24);w.clean_gate_spin.setDecimals(1)
    w.clean_gate_spin.setSingleStep(.5);w.clean_gate_spin.setSuffix(' dB');w.clean_gate_spin.setFixedWidth(58)
    w.clean_gate_spin.setKeyboardTracking(False);gate_row.addWidget(w.clean_gate_spin)
    w.clean_gate_reset=button('↺',lambda:w.clean_gate_spin.setValue(0),'knobReset');gate_row.addWidget(w.clean_gate_reset)
    w.clean_gate_slider.valueChanged.connect(lambda v:w.clean_gate_spin.setValue(v*.5))
    w.clean_gate_spin.valueChanged.connect(lambda v:w.clean_gate_slider.setValue(round(v*2)))
    w.clean_gate_spin.valueChanged.connect(w.edited)
    w.clean_gate_slider.mouseDoubleClickEvent=lambda event:w.clean_gate_spin.setValue(0)
    title_row.addWidget(w.clean_gate,1,2,Qt.AlignmentFlag.AlignRight);w.clean_gate.hide()
    surface_layout.addLayout(title_row)
    eq_strip=QFrame();eq_strip.setObjectName('eqStrip');eq_row=QHBoxLayout(eq_strip)
    w.eq_strip=eq_strip
    eq_row.setContentsMargins(2,6,2,7);eq_row.setSpacing(12)
    w.eq_sliders=[];w.eq_spins=[];w.eq_freqs=[];w.eq_widths=[];w.eq_labels=[];w.eq_resets=[]
    for index,freq in enumerate(EQ_FREQUENCIES):
        box=QWidget();column=QVBoxLayout(box);column.setContentsMargins(2,0,2,0);column.setSpacing(5)
        top=QHBoxLayout();top.setSpacing(4)
        band=label('L' if index==0 else ('H' if index==4 else str(index+1)));band.setStyleSheet(f'color:{frequency_color(freq).name()};font-weight:700;');top.addWidget(band)
        frequency=QDoubleSpinBox();frequency.setRange(20,20000);frequency.setDecimals(0)
        frequency.setValue(freq);frequency.setSuffix(' Hz');frequency.setFixedWidth(73)
        frequency.setKeyboardTracking(False);top.addWidget(frequency)
        top.addStretch()
        minimum=EQ_CUT
        gain=QDoubleSpinBox();gain.setRange(minimum,12);gain.setSingleStep(.1);gain.setDecimals(1)
        gain.setSpecialValueText('CUT')
        gain.setSuffix(' dB');gain.setFixedWidth(65);gain.setKeyboardTracking(False);top.addWidget(gain)
        reset=button('↺',lambda checked=False,i=index:w.reset_eq_band(i),'knobReset');w.eq_resets.append(reset)
        column.addLayout(top)
        slider=QSlider(Qt.Orientation.Horizontal);slider.setRange(round(minimum*10),120);slider.setValue(0)
        slider.setStyleSheet(f'QSlider::sub-page:horizontal {{background:{frequency_color(freq).name()};}} QSlider::handle:horizontal {{background:{frequency_color(freq).name()};}}')
        slider.valueChanged.connect(lambda value,spin=gain:spin.setValue(value/10))
        gain.valueChanged.connect(lambda value,s=slider:s.setValue(round(value*10)))
        gain.valueChanged.connect(w.edited);frequency.valueChanged.connect(w.edited)
        slider.mouseDoubleClickEvent=lambda event,spin=gain:spin.setValue(0)
        slider.wheelEvent=lambda event,index=index:w.eq_wheel(index,event)
        slider_row=QHBoxLayout();slider_row.setSpacing(3);slider_row.addWidget(slider,1);slider_row.addWidget(reset);column.addLayout(slider_row)
        width=QDoubleSpinBox();width.setRange(.2,8);width.setSingleStep(.1);width.setDecimals(2)
        width.setValue(.85);width.setPrefix('Q ');width.setFixedWidth(76);width.setKeyboardTracking(False)
        width.valueChanged.connect(w.edited)
        # Width is exposed in the details dialog; also editable with the mouse wheel over the graph.
        w.eq_widths.append(width)
        w.eq_freqs.append(frequency);w.eq_spins.append(gain);w.eq_sliders.append(slider);w.eq_labels.append(band)
        eq_row.addWidget(box,1)
    surface_layout.addWidget(eq_strip)
    graph_row=QHBoxLayout();graph_row.setContentsMargins(0,0,0,0);graph_row.setSpacing(4)
    w.wave=EnvelopeDisplay();w.wave.trimChanged.connect(w.wave_trim);w.wave.seekRequested.connect(w.play_processed_at)
    w.wave.bandChanged.connect(w.graph_band_changed);graph_row.addWidget(w.wave,1)
    pitch_box=QWidget();pitch_box.setFixedWidth(66);pitch_layout=QVBoxLayout(pitch_box)
    pitch_layout.setContentsMargins(0,10,0,8);pitch_layout.setSpacing(6)
    title=label('PITCH','section');title.setAlignment(Qt.AlignmentFlag.AlignCenter);pitch_layout.addWidget(title)
    up=label('+12','muted');up.setAlignment(Qt.AlignmentFlag.AlignCenter);pitch_layout.addWidget(up)
    w.pitch=QSlider(Qt.Orientation.Vertical);w.pitch.setRange(-120,120);w.pitch.setValue(0)
    pitch_layout.addWidget(w.pitch,1,Qt.AlignmentFlag.AlignHCenter)
    down=label('−12','muted');down.setAlignment(Qt.AlignmentFlag.AlignCenter);pitch_layout.addWidget(down)
    w.pitch_spin=QDoubleSpinBox();w.pitch_spin.setRange(-12,12);w.pitch_spin.setDecimals(1)
    w.pitch_spin.setSingleStep(.1);w.pitch_spin.setKeyboardTracking(False);w.pitch_spin.setFixedWidth(66)
    w.pitch.valueChanged.connect(lambda value:w.pitch_spin.setValue(value/10))
    w.pitch_spin.valueChanged.connect(lambda value:w.pitch.setValue(round(value*10)));w.pitch_spin.valueChanged.connect(w.edited)
    w.pitch.mouseDoubleClickEvent=lambda event:w.pitch_spin.setValue(0)
    w.pitch_reset=button('↺',lambda:w.pitch_spin.setValue(0),'knobReset')
    pitch_layout.addWidget(w.pitch_reset,0,Qt.AlignmentFlag.AlignHCenter)
    pitch_layout.addWidget(w.pitch_spin)
    semis=label('semitones','muted');semis.setAlignment(Qt.AlignmentFlag.AlignCenter);semis.setStyleSheet('font-size:10px;color:#c1c5cc;')
    pitch_layout.addWidget(semis);graph_row.addWidget(pitch_box)
    surface_layout.addLayout(graph_row,1)
    transport=QHBoxLayout();transport.setSpacing(7)
    w.play_button=button('▶',w.play_edit,'preview')
    w.stop_button=button('■',w.stop);w.stop_button.setFixedWidth(33)
    for b in (w.play_button,w.stop_button):transport.addWidget(b)
    w.play_original_button=button('▶',w.play_original,'original')
    for control,name in ((w.play_button,'Play or pause edited sound'),(w.play_original_button,'Play or pause original sound')):
        control.setFixedSize(54,36);control.setAccessibleName(name)
        control.setStyleSheet('padding:0;');control.setText('');control.setIconSize(QSize(24,24))
        control.transport_icons={}
        for playing in (False,True):
            pixmap=QPixmap(48,48);pixmap.setDevicePixelRatio(2);pixmap.fill(Qt.GlobalColor.transparent)
            painter=QPainter(pixmap);painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor('#f0e8fa' if control is w.play_original_button else '#252a31'))
            if playing:
                painter.drawRect(QRectF(5,3,5,18));painter.drawRect(QRectF(14,3,5,18))
            else:painter.drawPolygon(QPolygonF([QPointF(6,3),QPointF(21,12),QPointF(6,21)]))
            painter.end();control.transport_icons[playing]=QIcon(pixmap)
        control.setProperty('playing',False);control.setIcon(control.transport_icons[False])
    transport.addWidget(w.play_original_button)
    w.loop=QCheckBox('Loop');w.loop.toggled.connect(lambda x:setattr(w.player,'loop',x));transport.addWidget(w.loop)
    w.loop.toggled.connect(w.history_changed)
    w.loop.clicked.connect(w.loop_clicked)
    transport.addStretch()
    transport.addWidget(label('Space  pause / resume    ← →  0.25 s','muted'))
    surface_layout.addLayout(transport)
    main.addWidget(surface,1);w.wave_panel=surface
    # Compact always-present effects, freeing the canvas above.
    w.editor=QFrame();w.editor.setObjectName('strip');control_grid=QGridLayout(w.editor)
    control_grid.setContentsMargins(10,6,10,7);control_grid.setHorizontalSpacing(6)
    descriptors=[('fade_in_ms','Fade in',0,2000,20,1,' ms'),('fade_out_ms','Fade out',0,2000,20,1,' ms'),
                 ('speed','Speed',50,200,100,1,' %'),('reverb','Reverb',0,50,0,1,' %'),
                 ('polish','Polish',0,100,0,1,' %'),('compression','Compression',0,100,0,1,' %'),
                 ('gain_db','Gain',-24,18,0,.5,' dB'),('beautify','Beautify',0,100,0,1,' %')]
    for col,(key,*args) in enumerate(descriptors):
        control=Control(*args)
        control.spin.setFixedWidth(66 if key in ('fade_in_ms','fade_out_ms','gain_db') else 60)
        control.layout().itemAt(0).layout().setSpacing(3)
        if key in ('compression','beautify'):control.spin.setSpecialValueText('Off')
        control.setStyleSheet('QLabel {font-size:11px;color:#bec5cf;} QDoubleSpinBox {font-size:11px;padding:2px;}')
        control.changed.connect(w.edited);w.controls[key]=control;control_grid.addWidget(control,0,col)
    main.addWidget(w.editor)
    w.details=QDialog(w);w.details.setWindowTitle('Sound details');w.details.setMinimumWidth(650)
    details_layout=QVBoxLayout(w.details);details_layout.setSpacing(14)
    details_layout.addWidget(label('PRECISION & EXTRA EFFECTS','section'))
    details_grid=QGridLayout();details_grid.setHorizontalSpacing(22);details_grid.setVerticalSpacing(18)
    extra=[('start','Trim in',0,1,0,.001,' s'),('end','Trim out',0,1,1,.001,' s'),
           ('highpass','Low cut',0,500,0,1,' Hz'),('room','Reverb room size',0,100,35,1,' %'),
           ('denoise','Noise reduction',0,12,0,.5,' dB'),('noise_floor','Noise floor',-80,-20,-60,1,' dB')]
    for index,(key,*args) in enumerate(extra):
        control=Control(*args);control.changed.connect(w.edited);w.controls[key]=control
        details_grid.addWidget(control,index//2,index%2)
    details_layout.addLayout(details_grid)
    w.trim_info=label('','muted');details_layout.addWidget(w.trim_info)
    flags=QHBoxLayout();w.reverse=QCheckBox('Reverse');w.formants=QCheckBox('Preserve voice formants')
    w.reverse.toggled.connect(w.edited);w.formants.toggled.connect(w.edited)
    flags.addWidget(w.reverse);flags.addWidget(w.formants);flags.addStretch();details_layout.addLayout(flags)
    widths=QHBoxLayout();widths.addWidget(label('Band width:','muted'))
    for index,width in enumerate(w.eq_widths):widths.addWidget(label(str(index+1)));widths.addWidget(width)
    details_layout.addLayout(widths)
    details_layout.addWidget(label('Drag EQ points to choose a frequency. Mouse wheel changes Q (higher = narrower).','muted'))
    details_layout.addWidget(button('Done',w.details.hide))
    w.export_panel=QFrame();w.export_panel.setObjectName('strip');export=QVBoxLayout(w.export_panel)
    export.setContentsMargins(10,7,10,7);export.setSpacing(6)
    output=QHBoxLayout();output.setSpacing(6)
    w.output_name=QLineEdit();w.output_name.setPlaceholderText('Name your mix')
    w.output_name.returnPressed.connect(w.generate)
    w.output_name.textChanged.connect(w.history_changed);w.output_name.textChanged.connect(w.update_replace)
    output.addWidget(w.output_name,1)
    w.generate_button=button('Generate  →',w.generate,'primary');output.addWidget(w.generate_button);export.addLayout(output)
    options=QHBoxLayout();options.setSpacing(9)
    w.protect=QCheckBox('Protect peaks');w.protect.setChecked(False)
    w.protect.toggled.connect(w.edited);options.addWidget(w.protect)
    w.normalize=QCheckBox('Peak normalize');w.normalize.toggled.connect(w.edited);options.addWidget(w.normalize)
    w.normalize_target=QDoubleSpinBox();w.normalize_target.setRange(-24,-1);w.normalize_target.setValue(-3)
    w.normalize_target.setSuffix(' dB');w.normalize_target.setDecimals(1);w.normalize_target.setSingleStep(.5)
    w.normalize_target.setFixedWidth(77);w.normalize_target.setKeyboardTracking(False)
    w.normalize_target.valueChanged.connect(w.edited);options.addWidget(w.normalize_target)
    options.addStretch();options.addWidget(button('Trim / extra effects',w.details.show))
    w.replace_button=button('Replace',lambda:w.generate(replace_existing=True));w.replace_button.setEnabled(False)
    w.replace_button.setFixedWidth(w.generate_button.sizeHint().width());options.addWidget(w.replace_button)
    export.addLayout(options)
    main.addWidget(w.export_panel)
    w.split.addWidget(middle);w.split.addWidget(w.target);w.split.setStretchFactor(1,1);w.split.setSizes([190,1120,190])
    outer.addWidget(w.split,1)
    w.refresh_app_button=button('↻  Refresh app',w.refresh_app);w.source.layout().addWidget(w.refresh_app_button)
    from creative_tools import CreativeTools
    w.creative=CreativeTools(w,main,header,surface_layout,button,Control)
    # The first hot update may still be running an older refresh function which
    # cannot initialize newly introduced services. Run after the rebuild and
    # session restoration finish, regardless of the caller's version.
    QTimer.singleShot(0,lambda:w.ensure_history()
                      if hasattr(w,'ensure_history') and not w.closing else None)
