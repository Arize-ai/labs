"""The metrics. These are the only numbers the rest of the study is built on.

A reusable module: it must not import the study (``src.study``).
"""

import math

import numpy as np


def perplexity(p_gold, floor=0.0):
    """Multiplicative average of ``1 / p`` over the correct-option probabilities.

    ``1`` is perfect. A value of ``k`` means the model was, on average, as unsure
    as a blind pick among ``k`` options. ``floor`` raises probabilities below it so
    that an exact zero scores like a blind pick among ``1 / floor`` options instead
    of making the whole average infinite.
    """
    p_gold = np.clip(np.asarray(p_gold, dtype=float), floor, 1.0)
    return math.exp(-np.log(p_gold).mean())


def remaining_uncertainty(p_gold, n_options, floor):
    """Per question: the share of a blind guess's uncertainty still left.

    ``ln(1 / p) / ln(n)``. ``0`` is certain of the correct option, ``1`` is exactly
    a blind guess, and above ``1`` is worse than a blind guess. Unlike perplexity it
    is on the same scale whatever the number of options, so it may be averaged across
    questions that offered different numbers of options.
    """
    p_gold = np.clip(np.asarray(p_gold, dtype=float), floor, 1.0)
    return np.log(1.0 / p_gold) / np.log(np.asarray(n_options, dtype=float))


def geometric_mean(values):
    """The multiplicative average, used for the blind guess's number of options."""
    return math.exp(np.log(np.asarray(values, dtype=float)).mean())


def wilson_interval(successes, total, z=1.96):
    """95% Wilson score interval for a proportion, returned as ``(low, high)``.

    Steadier than the normal approximation for shares near 0 or 1, and for small
    samples. ``z`` is the standard-normal quantile (1.96 for 95%).
    """
    if total == 0:
        return (0.0, 0.0)
    p = successes / total
    denom = 1 + z**2 / total
    center = (p + z**2 / (2 * total)) / denom
    half = z * math.sqrt(p * (1 - p) / total + z**2 / (4 * total**2)) / denom
    return (center - half, center + half)
