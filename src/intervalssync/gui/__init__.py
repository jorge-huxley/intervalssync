"""Flet GUI for intervalssync."""


def main() -> None:
    """Explain how to install the GUI when only the CLI is installed."""
    try:
        from .app import main as launch
    except ModuleNotFoundError as exc:
        if exc.name not in {"flet", "flet_permission_handler", "flet_secure_storage"}:
            raise
        raise SystemExit('Install the GUI with: pip install "intervalssync[gui]"') from None
    launch()
