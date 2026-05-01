SIZE = 200

SLEEP_TIMEOUT_MS = 10 * 60 * 1000
VARIANT_INTERVAL_MS = (20000, 40000)
VARIANT_SHOW_MS = (1500, 3000)

IDLE_VARIANTS = ("idle", "blink", "yawn", "sit", "look_up")

EGG_VARIANTS = ("eat", "wand", "star_fx", "happy")

CORE_STATES = (
    "idle",
    "blink",
    "yawn",
    "sit",
    "look_up",
    "look_up_sit",
    "click",
    "drag",
    "glow",
    "shout",
    "inhale",
    "walk",
    "run",
    "float",
    "obstacle",
    "wand",
    "star_fx",
    "eat",
    "sleep",
    "sleep_sit",
    "happy",
    "follow",
    "chat",
    "alert",
    "focus",
)

SKIN_STATES = (
    "skin_classic",
    "skin_cap",
    "skin_strawberry",
    "skin_cake",
    "skin_ocean",
    "skin_explorer",
    "skin_wizard",
    "skin_chef",
)

ALL_STATES = CORE_STATES + SKIN_STATES

FALLBACK = {
    "blink": "idle",
    "yawn": "idle",
    "sit": "idle",
    "look_up": "idle",
    "look_up_sit": "sit",
    "sleep_sit": "sleep",
    "glow": "happy",
    "shout": "click",
    "inhale": "click",
    "walk": "idle",
    "run": "idle",
    "float": "idle",
    "obstacle": "run",
    "wand": "happy",
    "star_fx": "wand",
    "eat": "happy",
    "sleep": "idle",
    "happy": "idle",
    "follow": "idle",
    "chat": "idle",
    "focus": "idle",
    "alert": "shout",
    "skin_classic": "idle",
    "skin_cap": "idle",
    "skin_strawberry": "idle",
    "skin_cake": "idle",
    "skin_ocean": "idle",
    "skin_explorer": "idle",
    "skin_wizard": "idle",
    "skin_chef": "idle",
}

EGG_DURATIONS = {"eat": 3000, "wand": 1800, "star_fx": 2500, "happy": 2000}

EGG_MOOD = {"eat": 0.05, "wand": 0.05, "star_fx": 0.03}

EGG_SPEECH = {"eat": "eat", "wand": "wand", "star_fx": "star_fx"}

STATE_LABELS = {
    "idle": "待机",
    "blink": "眨眼",
    "yawn": "打哈欠",
    "sit": "坐着",
    "look_up": "抬头看",
    "click": "被点击",
    "drag": "拖拽",
    "glow": "发光",
    "shout": "喊叫",
    "inhale": "吸气",
    "walk": "走路",
    "run": "跑步",
    "float": "漂浮",
    "obstacle": "越过障碍",
    "wand": "魔杖",
    "star_fx": "星星特效",
    "eat": "吃东西",
    "sleep": "睡觉",
    "happy": "开心",
    "follow": "跟随",
    "chat": "对话",
    "look_up_sit": "坐姿抬头",
    "sleep_sit": "坐着睡",
    "focus": "专注",
    "alert": "警觉",
    "skin_classic": "经典",
    "skin_cap": "帽子",
    "skin_strawberry": "草莓",
    "skin_cake": "蛋糕",
    "skin_ocean": "海洋",
    "skin_explorer": "探险家",
    "skin_wizard": "巫师",
    "skin_chef": "厨师",
}


def resolve_state(state: str, available: set[str], fallback: dict[str, str] | None = None) -> str:
    fallback = FALLBACK if fallback is None else fallback
    visited: set[str] = set()
    current = state

    while current not in available:
        if current in visited:
            return "idle"
        visited.add(current)
        current = fallback.get(current, "idle")

    return current


def should_return_to_idle(current_state: str, scheduled_state: str) -> bool:
    return current_state == scheduled_state
