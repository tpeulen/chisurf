"""What the photon-counting-histogram models share: species as pairs of brightness and number."""

from __future__ import annotations

import chisurf.logging
from chisurf.core.fitting.parameter import FittingParameter
from chisurf.core.models.model import ModelCurve


class SpeciesModel(ModelCurve):
    """Histogram model with up to three species, each a brightness and a mean number.

    A species with a zero in either contributes nothing: it is switched off. Its parameters are
    fixed then, for they change nothing: left free they cost degrees of freedom and made the
    error matrix singular, so that no parameter had an error bar.
    """

    #: Most species the model fits.
    MAX_COMPONENTS = 3
    #: Values a species is given when it is switched on.
    DEFAULT_BRIGHTNESS = 2.0
    DEFAULT_OCCUPANCY = 3.0

    _brightness: list[FittingParameter]
    _numbers: list[FittingParameter]

    def _species_parameters(self, name: str, label: str, registry: str) -> None:
        """Create the pairs *name*1/N1 ...; the first species is on, the others are off."""

        def parameter(kind: str, text: str, i: int, start: float) -> FittingParameter:
            return FittingParameter(
                name=f"{kind}{i}",
                label_text=f"{text}<sub>{i}</sub>",
                value=start if i == 1 else 0.0,
                lb=0.0,
                ub=1.0e6,
                # On: a brightness or a number is never negative, and unbounded a fit runs both
                # numbers negative, which switches every species off.
                bounds_on=True,
                fixed=i > 1,
                registry_id=f"{registry}.{kind}{i}",
            )

        species = range(1, self.MAX_COMPONENTS + 1)
        self._brightness = [parameter(name, label, i, self.DEFAULT_BRIGHTNESS) for i in species]
        self._numbers = [parameter("N", "N", i, self.DEFAULT_OCCUPANCY) for i in species]

    def _species_parameter_rows(self) -> list:
        """The parameters as one (brightness, number) pair per row of the editor's table."""
        return [p for pair in zip(self._brightness, self._numbers) for p in pair]

    def _is_on(self, i: int) -> bool:
        return float(self._brightness[i].value) > 0.0 and float(self._numbers[i].value) > 0.0

    @property
    def species(self) -> list[tuple[float, float]]:
        """The (brightness, number) pairs of the species that are switched on."""
        return [
            (float(self._brightness[i].value), float(self._numbers[i].value))
            for i in range(self.MAX_COMPONENTS)
            if self._is_on(i)
        ]

    @property
    def n_components(self) -> int:
        """Number of species switched on."""
        return len(self.species)

    def add_component(self) -> None:
        """Switch on the next species with default values, free to fit."""
        for i, (brightness, number) in enumerate(zip(self._brightness, self._numbers)):
            if self._is_on(i):
                continue
            brightness.value, number.value = self.DEFAULT_BRIGHTNESS, self.DEFAULT_OCCUPANCY
            brightness.fixed = number.fixed = False
            return
        chisurf.logging.info(f"{self.name}: at most {self.MAX_COMPONENTS} species")

    def remove_component(self) -> None:
        """Switch off the last species that is on; one always remains."""
        on = [i for i in range(self.MAX_COMPONENTS) if self._is_on(i)]
        if len(on) <= 1:
            chisurf.logging.info(f"{self.name}: at least one species is required")
            return
        for parameter in (self._brightness[on[-1]], self._numbers[on[-1]]):
            parameter.value = 0.0
            parameter.fixed = True
