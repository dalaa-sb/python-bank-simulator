"""Experimental reinforcement learning demo. Needs the packages in requirements-rl.txt.

The environment always rewards suggesting a transfer, so this shows how the training loop
works. It is not financial advice and does not look at the account.
"""

import logging

import numpy as np

logger = logging.getLogger(__name__)

SUGGEST_TRANSFER = 1
OBSERVATION = np.array([0.1, 0.5], dtype=np.float32)


def suggests_transfer() -> bool:
    try:
        # Imported here because these are optional and slow to load
        import gymnasium as gym
        from stable_baselines3 import PPO
    except ImportError:
        logger.info("Transfer suggestions are off: requirements-rl.txt is not installed")
        return False

    class BankingEnv(gym.Env):
        action_space = gym.spaces.Discrete(2)
        observation_space = gym.spaces.Box(low=0, high=1, shape=(2,), dtype=np.float32)

        def reset(self, seed=None, options=None):
            super().reset(seed=seed)
            return OBSERVATION, {}

        def step(self, action):
            reward = 1.0 if action == SUGGEST_TRANSFER else 0.0
            return OBSERVATION, reward, True, False, {}

    try:
        model = PPO("MlpPolicy", BankingEnv(), verbose=0)
        model.learn(total_timesteps=100)
        action, _ = model.predict(OBSERVATION)
    except Exception:
        # The transfer is already saved, so a failing demo must not look like a failed transfer
        logger.exception("Transfer suggestion failed")
        return False
    return int(action) == SUGGEST_TRANSFER
