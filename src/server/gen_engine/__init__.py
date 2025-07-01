"""
Content Generation Engine Package
==================================

Content generation engines for games, stories, and other interactive content.

Components:
- GameGen: Game content and mechanics generation
- StoryGen: Story and narrative content generation
"""

# Import content generation engines
from .game_gen.game import Game as GameGen

# Import story generation (if available)
try:
    from .story_gen import StoryGen
except ImportError:
    # StoryGen might not be implemented yet
    class StoryGen:
        """Placeholder for story generation engine."""
        pass

# Export all generators
__all__ = [
    'GameGen',
    'StoryGen',
]