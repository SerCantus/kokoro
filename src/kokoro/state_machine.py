import collections
from typing import Dict, List


class StateMachine:
    def __init__(self):
        self.history = collections.deque(maxlen=5)

    def get_current_state(self) -> Dict[str, float]:
        return self.history[0] if len(self.history) > 0 else {}

    def get_history(self) -> List[Dict[str, float]]:
        return list(self.history)

    def update_state(self, new_state: Dict[str, float]):
        self.history.appendleft(new_state)
