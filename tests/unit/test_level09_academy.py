from vanguard.application.academy_paths import GUIDES, PATHS, path_for
from vanguard.domain.academy import check_exercise_answer
from vanguard.domain.engine.registry import FORMULA_REGISTRY


def test_all_formula_lessons_and_paths():
    assert set(GUIDES) == set(PATHS)
    assert all(path_for(k) in PATHS for k in FORMULA_REGISTRY)
    assert len(FORMULA_REGISTRY) == 45
    for k, e in FORMULA_REGISTRY.items():
        assert check_exercise_answer(k, e.exercise_expected).correct
        assert not check_exercise_answer(k, "NaN").correct
        assert not check_exercise_answer(k, "Infinity").correct
        assert not check_exercise_answer(k, "1e999999").correct
    assert path_for("CORP.FCFF") == "Financial modeling"
    assert path_for("PF.TWR") == "Portfolio management"


def test_fraction_percent_answer_and_invalid_unit():
    assert check_exercise_answer("FS.ROE", "25%").correct
    assert not check_exercise_answer("FS.NWC", "140%").correct
    assert not check_exercise_answer("FS.ROE", "25%%").correct
