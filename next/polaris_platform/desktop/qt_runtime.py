"""Qt application setup shared by desktop entry points."""


def prepare_qt_application():
    """Initialize WebEngine before creating the desktop's graphics device."""
    from PySide6.QtCore import QCoreApplication, Qt
    if QCoreApplication.instance() is None:
        QCoreApplication.setAttribute(Qt.AA_ShareOpenGLContexts)
        from PySide6.QtWebEngineQuick import QtWebEngineQuick
        QtWebEngineQuick.initialize()
