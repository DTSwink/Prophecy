"""Reload Python/UI code inside the existing native studio window."""
from dataclasses import asdict
import hashlib
from pathlib import Path
import sys
import types

MODULES=('clean_audio','noise_cleanup','beautify_audio','creative_audio','audio_engine','studio_history','saved_rename','source_timeline','audio_player','studio_theme',
         'visual_audio','envelope_display','creative_tools','studio_layout','hot_reload','app')
DSP_MODULES=('clean_audio','noise_cleanup','beautify_audio','creative_audio','audio_engine')
HERE=Path(__file__).resolve().parent


def fingerprints():
    return {name:hashlib.sha256((HERE/(name+'.py')).read_bytes()).hexdigest() for name in MODULES}


def restore_modules(previous):
    for name,module in previous.items():
        if module is None:sys.modules.pop(name,None)
        else:sys.modules[name]=module


def stage_modules():
    # Compile every file before publishing anything. Execute in fresh namespaces
    # so old methods remain usable if loading or rebuilding fails.
    sources={name:(HERE/(name+'.py')).read_bytes() for name in MODULES}
    code={name:compile(source,str(HERE/(name+'.py')),'exec') for name,source in sources.items()}
    previous={name:sys.modules.get(name) for name in MODULES}
    close_clean=getattr(previous.get('clean_audio'),'close_idle_worker',None)
    if close_clean is not None:close_clean()
    modules={}
    try:
        for name in MODULES:
            module=types.ModuleType(name)
            module.__file__=str(HERE/(name+'.py'));module.__package__=''
            sys.modules[name]=module;modules[name]=module
            exec(code[name],module.__dict__)
    except BaseException:
        restore_modules(previous)
        raise
    hashes={name:hashlib.sha256(source).hexdigest() for name,source in sources.items()}
    return modules,previous,hashes


def reconnect(w):
    for timer,handler in ((w.timer,w.playback_tick),(w.live_timer,w.refresh_live),(w.identity_timer,w.record_identity)):
        timer.stop();timer.timeout.disconnect();timer.timeout.connect(handler)
    w.generate_shortcut.activated.disconnect();w.generate_shortcut.activated.connect(w.generate)


def apply_refresh(w,session):
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QApplication
    if hasattr(w,'history'):
        w.history.flush();w.history.suspended=True
    try:modules,previous,hashes=stage_modules()
    except BaseException:
        if hasattr(w,'history'):w.history.suspended=False
        raise
    new=modules['app'];engine=modules['audio_engine']
    old_class=type(w);old_state=dict(w.__dict__)
    root=w.centralWidget();details=w.details
    details_visible=details.isVisible();split=w.split.sizes()
    view=(w.wave.view_start,w.wave.view_seconds,w.wave.hold_view)
    folders=[]
    for pane in (w.source,w.target):
        item=pane.list.currentItem()
        folders.append((pane.search.text(),pane.recursive.isChecked(),
                        item.data(Qt.ItemDataRole.UserRole) if item else None,pane.list.verticalScrollBar().value()))
    playing=w.play_mode
    playback=w.player.snapshot() if playing else None
    position=w.player.position() if playing else 0.
    paused=w.player.paused;volume=w.player.volume
    audible_timeline=w.player.snapshot_state()[3] if playback is not None else None
    audible_settings=audible_timeline.settings if audible_timeline is not None else (w.wave.timeline(playback[0]).settings if playback is not None else None)
    cached=w.result;cached_settings=w.result_settings
    analysis=w.wave.source;render_analysis=w.wave.processed
    overview=getattr(w.wave,'processed_overview',None);overview_colors=getattr(w.wave,'overview_colors',None)
    items=w.creative.items;selected=w.creative.sequence.currentRow()
    edit_audio=w.creative.edit_audio;edit_session=w.creative.edit_session
    dsp_changed=any(hashes[name]!=w.code_fingerprints.get(name) for name in DSP_MODULES)
    need_render=dsp_changed or cached is None or cached_settings is None or asdict(cached_settings)!=session['settings']
    app=QApplication.instance();stylesheet=app.styleSheet()
    w.stop();w.live_timer.stop();w.identity_timer.stop()
    w.setUpdatesEnabled(False)
    w.takeCentralWidget();root.hide();root.setParent(w);details.hide()
    try:
        w.__class__=new.Studio
        w.controls={};w.resetting=True;w.player=new.Player();w.player.volume=volume
        w.result=None;w.result_settings=None;w.play_mode=None
        if dsp_changed:w.render_cache=engine.RenderCache()
        modules['studio_layout'].build(w,{},session['source'],session['target'],new.label,new.button,new.panel,
                                       new.Control,new.FolderPane,new.StatusLabel)
        reconnect(w)
        if w.audio is not None:
            w.install_audio(w.audio,analysis,session)
        else:
            w.reset_controls()
        w.creative.items=[{**item,'settings':engine.Settings(**asdict(item['settings'])),
                           'cache':engine.RenderCache(max_bytes=16*1024*1024) if dsp_changed else item['cache']} for item in items]
        w.creative.edit_audio=edit_audio;w.creative.edit_session=edit_session
        w.creative.mode=session.get('studio_mode','edit')
        w.creative.crossfade_button.setChecked(w.creative.mode=='stitch')
        w.creative.refresh_list(selected);w.creative.restore_session(session)
        w.live_timer.stop()
        w.wave.processed_overview=overview;w.wave.overview_colors=overview_colors
        if cached is not None and cached_settings is not None:
            migrated=engine.Settings(**asdict(cached_settings))
            w.accept_result(cached,migrated,render_analysis)
            # Pending settings stay visible, even when the audible preview is
            # the last completed render while a newer edit is being rebuilt.
            w.wave.settings=w.current_settings()
        for pane,(query,recursive,selected_path,scroll) in zip((w.source,w.target),folders):
            pane.recursive.setChecked(recursive);pane.search.setText(query)
            pane.list.blockSignals(True)
            for i in range(pane.list.count()):
                if pane.list.item(i).data(Qt.ItemDataRole.UserRole)==selected_path:pane.list.setCurrentRow(i);break
            pane.list.blockSignals(False);pane.list.verticalScrollBar().setValue(scroll)
        w.split.setSizes(split)
        w.wave.view_start,w.wave.view_seconds,w.wave.hold_view=view
        if playback is not None:
            samples,rate,_=playback
            if playing=='original':
                original_settings=w.original_settings()
                source_position=modules['source_timeline'].SourceTimeline(w.audio.duration,audible_settings,w.audio.rate).source_position(position)
                samples=modules['creative_audio'].trim_samples(w.audio,original_settings);rate=w.audio.rate
                position=w.wave.timeline(settings=original_settings).output_position(source_position)
                audible_settings=original_settings
            w.wave.remember_render(samples,engine.Settings(**asdict(audible_settings)))
            w.play_data(samples,rate,playing,seconds=position,paused=paused)
            w.wave.view_start,w.wave.view_seconds,w.wave.hold_view=view
            w.wave.show_playback(samples,rate,round(position*rate),playing,paused=paused,follow=False)
        app.setStyleSheet(new.STYLE)
        w.code_fingerprints=hashes
        w.refresh_pending=False;w.centralWidget().setEnabled(True);w.update_enabled()
        if need_render and w.audio is not None:
            w.result_settings=None;w.live_timer.start(0)
        if details_visible:w.details.show()
        w.status.setText('App refreshed in place. Your edit and playback position are preserved.')
        w.record_identity()
    except Exception:
        w.live_timer.stop();w.timer.stop();w.player.stop()
        failed_root=w.takeCentralWidget()
        failed_details=w.details
        w.__class__=old_class;w.__dict__.clear();w.__dict__.update(old_state)
        restore_modules(previous);reconnect(w)
        w.setCentralWidget(root);root.show();root.setEnabled(True)
        app.setStyleSheet(stylesheet)
        if details_visible:details.show()
        if playback is not None:w.play_data(playback[0],playback[1],playing,seconds=position,paused=paused)
        w.wave.view_start,w.wave.view_seconds,w.wave.hold_view=view
        if failed_root is not None:failed_root.deleteLater()
        if failed_details is not details:failed_details.deleteLater()
        raise
    else:
        root.deleteLater();details.deleteLater()
    finally:
        if hasattr(w,'ensure_history'):w.ensure_history()
        if hasattr(w,'history'):
            w.history.suspended=False;w.history.current=w.history.snapshot()
        w.setUpdatesEnabled(True);w.update()
