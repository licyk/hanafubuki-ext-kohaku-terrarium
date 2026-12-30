"""Install and repair KT using the target Python's supervised package script."""

import argparse
from pathlib import Path

from package_environment import isolated_packages


def execute(mode, operand):
    with isolated_packages() as packages:
        if mode == "install":
            packages.install(requirements=Path(operand), upgrade=True)
            packages.check("kohakuterrarium")
            return
        from sd_webui_all_in_one.package_analyzer import Version

        version = Version.try_parse(operand)
        if version is None:
            raise ValueError("Invalid KohakuTerrarium version")
        if mode == "repair-dependencies":
            actual = Version.try_parse(packages.metadata("kohakuterrarium").version)
            if actual != version:
                raise RuntimeError("The installed KohakuTerrarium version changed; check again")
        packages.install(f"kohakuterrarium=={operand}", no_deps=mode == "repair-package")
        actual = Version.try_parse(packages.metadata("kohakuterrarium").version)
        if actual != version:
            raise RuntimeError("The requested KohakuTerrarium version was not installed")
        if mode == "repair-dependencies":
            packages.check("kohakuterrarium")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("install", "repair-package", "repair-dependencies"))
    parser.add_argument("operand")
    options = parser.parse_args()
    execute(options.mode, options.operand)
