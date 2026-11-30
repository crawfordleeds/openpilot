import ast
import pathlib
import sys

TEST = pathlib.Path("openpilot/selfdrive/controls/tests/test_launch_boost_planner.py")
REPORT = pathlib.Path("tools/ody/drive_report/stop_launch_report.py")
TESTS = [
  "test_launch_raises_model_accel_without_lead",
  "test_launch_never_beats_stopped_lead",
  "test_low_set_speed_caps_launch",
  "test_no_launch_when_dec_holds_acc",
  "test_no_launch_when_experimental_off",
]
LAUNCH_MOD = "openpilot.selfdrive.controls.lib.launch_boost"


def parse(path, fails):
  try:
    src = path.read_text(encoding="utf-8")
    return src, ast.parse(src)
  except (OSError, SyntaxError) as e:
    fails.append(f"{path}: cannot read/parse: {e}")
    return None, None


def imports_name(tree, module, name):
  return any(isinstance(n, ast.ImportFrom) and n.module == module and any(a.name == name for a in n.names) for n in ast.walk(tree))


def main():
  fails = []

  src, tree = parse(TEST, fails)
  if tree is not None:
    funcs = {n.name for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)}
    for name in TESTS:
      if name not in funcs:
        fails.append(f"{TEST}: missing {name}")
    ok = False
    for n in tree.body:
      if isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "ACTUATOR_DELAY" for t in n.targets):
        ok = isinstance(n.value, ast.Constant) and n.value.value == 0.5
    if not ok:
      fails.append(f"{TEST}: ACTUATOR_DELAY = 0.5 not assigned")
    if "longitudinalActuatorDelay = ACTUATOR_DELAY" not in src:
      fails.append(f"{TEST}: longitudinalActuatorDelay = ACTUATOR_DELAY not found")
    if not imports_name(tree, LAUNCH_MOD, "LAUNCH_MAX_ACCEL"):
      fails.append(f"{TEST}: LAUNCH_MAX_ACCEL not imported from {LAUNCH_MOD}")

  src, tree = parse(REPORT, fails)
  if tree is not None:
    if not imports_name(tree, LAUNCH_MOD, "GreenLightLaunch"):
      fails.append(f"{REPORT}: GreenLightLaunch not imported from {LAUNCH_MOD}")
    for n in tree.body:
      if isinstance(n, ast.Assign):
        for t in n.targets:
          if isinstance(t, ast.Name) and (t.id == "T_IDXS_MPC" or t.id.startswith("LAUNCH_")):
            fails.append(f"{REPORT}: module-level assign to {t.id}")
    fn = next((n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "green_light_accel"), None)
    if fn is None or not any(isinstance(c, ast.Call) and isinstance(c.func, ast.Name) and c.func.id == "GreenLightLaunch" for c in ast.walk(fn)):
      fails.append(f"{REPORT}: green_light_accel does not call GreenLightLaunch")
    if "np.interp(LAUNCH_COMMIT_T" in src:
      fails.append(f"{REPORT}: old np.interp(LAUNCH_COMMIT_T copy still present")

  for f in fails:
    print(f)
  if fails:
    return 1
  print("ok")
  return 0


if __name__ == "__main__":
  sys.exit(main())
