"""Río Bastión game package."""


def main():
    """Launch the game manager without requiring SDL for domain imports."""
    from .main import main as launch

    launch()
