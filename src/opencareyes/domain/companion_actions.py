"""Shared commands for the blue fish gallery, desktop menu and pack importer.

The first 24 entries keep the order of YunYueSama's gallery.
https://github.com/YunYueSama/codex-deepseek-pet (adapted for OpenCareEyes)
"""

from typing import NamedTuple


class PetTrick(NamedTuple):
    command: str
    title: str
    action: str
    clip: str

    @property
    def event(self) -> str:
        return f'item.{self.command}'


FISH_TRICKS = (
    PetTrick('stretch', '伸懒腰', 'yawn', 'stretch'),
    PetTrick('curtsy', '整理裙摆', 'curtsy', 'curtsy'),
    PetTrick('hum', '哼歌', 'hum', 'hum'),
    PetTrick('proud', '得意', 'proud', 'proud'),
    PetTrick('pout', '鼓脸', 'click_reaction', 'pout'),
    PetTrick('surprise', '星星眼', 'right_click_reaction', 'surprise'),
    PetTrick('wave', '招手', 'rest_prompt', 'wave'),
    PetTrick('dance', '跳舞', 'dance', 'dance'),
    PetTrick('jump', '跳起来', 'jump', 'jump'),
    PetTrick('peek', '探头', 'peek', 'peek'),
    PetTrick('tail-sway', '摆尾巴', 'edge_paw', 'tail-sway'),
    PetTrick('curl', '打盹', 'nap', 'curl'),
    PetTrick('think', '托腮想想', 'think', 'think'),
    PetTrick('dictionary', '查词典', 'dictionary', 'dictionary'),
    PetTrick('review', '再看一遍', 'review', 'review'),
    PetTrick('sorry', '道歉', 'sorry', 'sorry'),
    PetTrick('shock', '吓一跳', 'shock', 'shock'),
    PetTrick('sad', '委屈', 'sad', 'sad'),
    PetTrick('protest', '抗议', 'protest', 'protest'),
    PetTrick('sneak', '偷吃', 'sneak', 'sneak'),
    PetTrick('feed', '吃点心', 'eat', 'eat'),
    PetTrick('meal-break', '吃饭团', 'play', 'meal-break'),
    PetTrick('token-game', '拼字', 'token-game', 'token-game'),
    PetTrick('satisfied', '吃饱了', 'satisfied', 'satisfied'),
    PetTrick('waiting', '等回复', 'waiting', 'waiting'),
    PetTrick('understood', '我懂了', 'understood', 'understood'),
    PetTrick('recheck', '再核对', 'recheck', 'recheck'),
    PetTrick('hungry', '肚子饿', 'hungry', 'hungry'),
    PetTrick('wake', '睡醒了', 'wake', 'wake'),
    PetTrick('dizzy', '晕乎乎', 'dizzy', 'dizzy'),
)

FISH_GROUPS = (
    ('小动作', ('stretch', 'curtsy', 'hum', 'proud', 'pout', 'surprise')),
    ('一起玩', ('wave', 'dance', 'jump', 'peek', 'tail-sway', 'token-game')),
    ('小情绪', ('sorry', 'shock', 'sad', 'protest', 'dizzy')),
    ('陪你学习', ('think', 'dictionary', 'review', 'waiting', 'understood', 'recheck')),
    ('吃饭和休息', ('hungry', 'sneak', 'feed', 'meal-break', 'satisfied', 'curl', 'wake')),
)
TRICK_BY_COMMAND = {trick.command: trick for trick in FISH_TRICKS}
FISH_EVENTS = {trick.event: trick.action for trick in FISH_TRICKS}

# Stroll timing in 50 ms frames. Two gait cycles with turns in place at
# either end and a front-facing crossing in the middle of the U-turn.
STROLL_KEYS = (0, 5, 25, 34, 54, 59)
STROLL_RETURN = 30
