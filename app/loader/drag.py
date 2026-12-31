"""Drag finished files out of the window, straight into an editor, a chat or a folder. The page cannot do this itself."""
import os

from .paths import MAC, WIN

_source = None


def start(window, paths):
    """Hand real files to the system's own drag, while the mouse button is still down."""
    paths = [os.path.normpath(p) for p in paths]
    if WIN:
        _windows(window.native, paths)
    elif MAC:
        _mac(window.native, paths)


def _windows(form, paths):
    from System import Action
    from System.Collections.Specialized import StringCollection
    from System.Windows.Forms import Control, DataObject, DragDropEffects, MouseButtons

    def go():
        try:
            if Control.MouseButtons != MouseButtons.Left:
                return  # already let go
            files = StringCollection()
            for p in paths:
                files.Add(p)
            data = DataObject()
            data.SetFileDropList(files)
            form.DoDragDrop(data, DragDropEffects.Copy)
        except Exception:
            pass  # the folder button does the same job
    form.BeginInvoke(Action(go))


def _mac(window, paths):
    from PyObjCTools import AppHelper

    def go():
        global _source
        try:
            import AppKit
            import objc
            if not AppKit.NSEvent.pressedMouseButtons() & 1:
                return
            if _source is None:
                class UDDragSource(AppKit.NSObject, protocols=[objc.protocolNamed("NSDraggingSource")]):
                    def draggingSession_sourceOperationMaskForDraggingContext_(self, session, context):
                        return AppKit.NSDragOperationCopy
                _source = UDDragSource.alloc().init()
            at, items = window.mouseLocationOutsideOfEventStream(), []
            for p in paths:
                item = AppKit.NSDraggingItem.alloc().initWithPasteboardWriter_(AppKit.NSURL.fileURLWithPath_(p))
                item.setDraggingFrame_contents_(AppKit.NSMakeRect(at.x - 24, at.y - 24, 48, 48), AppKit.NSWorkspace.sharedWorkspace().iconForFile_(p))
                items.append(item)
            event = AppKit.NSEvent.mouseEventWithType_location_modifierFlags_timestamp_windowNumber_context_eventNumber_clickCount_pressure_(
                AppKit.NSEventTypeLeftMouseDragged, at, 0, AppKit.NSProcessInfo.processInfo().systemUptime(), window.windowNumber(), None, 0, 1, 1.0)
            window.contentView().beginDraggingSessionWithItems_event_source_(items, event, _source)
        except Exception:
            pass
    AppHelper.callAfter(go)
