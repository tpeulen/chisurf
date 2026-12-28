"""Chi2 evaluators."""

from __future__ import annotations

from typing import Any

from .base import Evaluator, EvaluatorResult


class Chi2Evaluator(Evaluator):
    """Evaluates total chi2 over a set of distance restraints.

    A pair with an empty volume has no model distance. The sum is that of the other
    pairs, and ``extra["n_missing"]`` says how many are missing; without any pair the
    value is NaN, because 0 would be a perfect agreement.
    """

    def __init__(self, name: str, restraints: list[dict[str, Any]]) -> None:
        super().__init__(name)
        self.restraints = restraints

    def evaluate(
        self,
        av_cache: dict[str, Any],
        bodies: list[Any] | None = None,
    ) -> EvaluatorResult:
        from ..core.distance import chi2_score, model_distance

        total_chi2 = 0.0
        n_valid = 0
        for r in self.restraints:
            pos1 = r["position1"]
            pos2 = r["position2"]
            av1 = av_cache.get(pos1)
            av2 = av_cache.get(pos2)
            if av1 is None or av2 is None or not av1.has_volume or not av2.has_volume:
                continue

            d_type = r.get("distance_type", "RDAMean")
            f_rad = r.get("forster_radius", 52.0)
            d_model = model_distance(av1, av2, d_type, f_rad)

            d_exp = float(r.get("distance", 0.0))
            err_neg = float(r.get("error_neg", 5.0))
            err_pos = float(r.get("error_pos", 5.0))

            total_chi2 += chi2_score(d_model, d_exp, err_neg, err_pos)
            n_valid += 1

        n_missing = len(self.restraints) - n_valid
        if n_valid == 0 and n_missing:
            total_chi2 = float("nan")
        return EvaluatorResult(self.name, total_chi2, "", {"n_missing": n_missing})


class ReducedChi2Evaluator(Evaluator):
    """Evaluates reduced chi2, i.e., chi2 / (n_valid - 1).

    Pairs with an empty volume are treated as in :class:`Chi2Evaluator`.
    """

    def __init__(self, name: str, restraints: list[dict[str, Any]]) -> None:
        super().__init__(name)
        self.restraints = restraints

    def evaluate(
        self,
        av_cache: dict[str, Any],
        bodies: list[Any] | None = None,
    ) -> EvaluatorResult:
        from ..core.distance import chi2_score, model_distance

        total_chi2 = 0.0
        n_valid = 0
        for r in self.restraints:
            pos1 = r["position1"]
            pos2 = r["position2"]
            av1 = av_cache.get(pos1)
            av2 = av_cache.get(pos2)
            if av1 is None or av2 is None or not av1.has_volume or not av2.has_volume:
                continue

            d_type = r.get("distance_type", "RDAMean")
            f_rad = r.get("forster_radius", 52.0)
            d_model = model_distance(av1, av2, d_type, f_rad)

            d_exp = float(r.get("distance", 0.0))
            err_neg = float(r.get("error_neg", 5.0))
            err_pos = float(r.get("error_pos", 5.0))

            total_chi2 += chi2_score(d_model, d_exp, err_neg, err_pos)
            n_valid += 1

        if n_valid > 1:
            val = total_chi2 / (n_valid - 1)
        else:
            val = total_chi2

        n_missing = len(self.restraints) - n_valid
        if n_valid == 0 and n_missing:
            val = float("nan")
        return EvaluatorResult(self.name, val, "", {"n_missing": n_missing})


class Chi2ContributionEvaluator(Evaluator):
    """Evaluates the chi2 contribution for one specific distance."""

    def __init__(
        self,
        name: str,
        position1: str,
        position2: str,
        distance: float,
        error_neg: float,
        error_pos: float,
        distance_type: str = "RDAMean",
        forster_radius: float = 52.0,
    ) -> None:
        super().__init__(name)
        self.position1 = position1
        self.position2 = position2
        self.distance = distance
        self.error_neg = error_neg
        self.error_pos = error_pos
        self.distance_type = distance_type
        self.forster_radius = forster_radius

    def evaluate(
        self,
        av_cache: dict[str, Any],
        bodies: list[Any] | None = None,
    ) -> EvaluatorResult:
        av1 = av_cache.get(self.position1)
        av2 = av_cache.get(self.position2)
        if av1 is None or av2 is None or not av1.has_volume or not av2.has_volume:
            return EvaluatorResult(self.name, float("nan"), "")

        from ..core.distance import chi2_score, model_distance

        d_model = model_distance(av1, av2, self.distance_type, self.forster_radius)
        contrib = chi2_score(d_model, self.distance, self.error_neg, self.error_pos)
        return EvaluatorResult(self.name, float(contrib), "")
