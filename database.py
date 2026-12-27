import asyncio
from collections import defaultdict, deque

queues = defaultdict(deque)
current_tracks = {}
repeat_modes = defaultdict(lambda: "off")
volumes = defaultdict(lambda: 100)

group_locks = defaultdict(asyncio.Lock)
active_groups = set()
paused_groups = set()

def get_queue(chat_id):
    return queues[chat_id]

def queue_length(chat_id):
    return len(queues[chat_id])

def clear_queue(chat_id):
    queues[chat_id].clear()
    current_tracks.pop(chat_id, None)
    repeat_modes[chat_id] = "off"
    paused_groups.discard(chat_id)

def get_repeat(chat_id):
    return repeat_modes[chat_id]

def set_repeat(chat_id, mode):
    repeat_modes[chat_id] = mode

def get_volume(chat_id):
    return volumes[chat_id]

def set_volume(chat_id, value):
    volumes[chat_id] = max(1, min(200, int(value)))