#!/usr/bin/env python3
"""
Python 2 to Python 3 Dependency Analyzer

Analyzes a Python 2 project directory to identify third-party dependencies
and checks their Python 3 compatibility via PyPI.
"""

import os
import re
import ast
import json
import argparse
import sys
from pathlib import Path
from typing import Set, Dict, List, Optional
from urllib import request
from urllib.error import HTTPError, URLError
import time


class DependencyAnalyzer:
    """Analyzes Python 2 projects for third-party dependencies."""

    STDLIB_MODULES_PY2 = {
        # Common Python 2 standard library modules
        'os', 'sys', 're', 'json', 'urllib', 'urllib2', 'urlparse', 'httplib',
        'ConfigParser', 'StringIO', 'cStringIO', 'UserDict', 'UserList',
        'UserString', 'itertools', 'collections', 'datetime', 'time', 'math',
        'random', 'subprocess', 'threading', 'multiprocessing', 'socket',
        'email', 'logging', 'unittest', 'argparse', 'xml', 'csv', 'sqlite3',
        'pickle', 'cPickle', 'copy', 'functools', 'operator', 'struct',
        'base64', 'hashlib', 'hmac', 'uuid', 'warnings', 'contextlib',
        'abc', 'tempfile', 'shutil', 'glob', 'fnmatch', 'gzip', 'zipfile',
        'tarfile', 'zlib', 'io', 'codecs', 'encodings', '__future__', '__builtin__'
    }

    def __init__(self, directory: str):
        self.directory = Path(directory)
        self.dependencies: Set[str] = set()
        self.import_sources: Dict[str, List[str]] = {}

    def analyze(self) -> Set[str]:
        """Analyze the directory for all dependencies."""
        print(f"Analyzing directory: {self.directory}")

        # Parse requirements files
        self._parse_requirements_files()

        # Parse setup.py
        self._parse_setup_py()

        # Parse all Python files for imports
        self._parse_python_files()

        return self.dependencies

    def _parse_requirements_files(self):
        """Parse requirements.txt and similar files."""
        req_patterns = ['requirements*.txt', 'requirements/*.txt']

        for pattern in req_patterns:
            for req_file in self.directory.rglob(pattern):
                print(f"  Found requirements file: {req_file}")
                try:
                    with open(req_file, 'r', encoding='utf-8') as f:
                        for line in f:
                            line = line.strip()
                            # Skip comments and empty lines
                            if not line or line.startswith('#'):
                                continue
                            # Skip -e editable installs and other flags
                            if line.startswith('-'):
                                continue

                            # Extract package name (before ==, >=, etc.)
                            pkg_name = re.split(r'[=<>!]', line)[0].strip()
                            if pkg_name:
                                self.dependencies.add(pkg_name)
                                self._add_source(pkg_name, str(req_file))
                except Exception as e:
                    print(f"    Warning: Could not parse {req_file}: {e}")

    def _parse_setup_py(self):
        """Parse setup.py for install_requires."""
        setup_files = list(self.directory.rglob('setup.py'))

        for setup_file in setup_files:
            print(f"  Found setup.py: {setup_file}")
            try:
                with open(setup_file, 'r', encoding='utf-8') as f:
                    content = f.read()

                # Look for install_requires
                install_requires_pattern = r"install_requires\s*=\s*\[(.*?)\]"
                matches = re.findall(install_requires_pattern, content, re.DOTALL)

                for match in matches:
                    # Extract package names from strings
                    packages = re.findall(r'["\']([^"\']+)["\']', match)
                    for pkg in packages:
                        pkg_name = re.split(r'[=<>!]', pkg)[0].strip()
                        if pkg_name:
                            self.dependencies.add(pkg_name)
                            self._add_source(pkg_name, str(setup_file))
            except Exception as e:
                print(f"    Warning: Could not parse {setup_file}: {e}")

    def _parse_python_files(self):
        """Parse all Python files for import statements."""
        python_files = list(self.directory.rglob('*.py'))
        print(f"  Scanning {len(python_files)} Python files for imports...")

        for py_file in python_files:
            try:
                with open(py_file, 'r', encoding='utf-8', errors='ignore') as f:
                    content = f.read()

                # Try to parse with AST
                try:
                    tree = ast.parse(content)
                    for node in ast.walk(tree):
                        if isinstance(node, ast.Import):
                            for alias in node.names:
                                module = alias.name.split('.')[0]
                                if self._is_third_party(module):
                                    self.dependencies.add(module)
                                    self._add_source(module, str(py_file))

                        elif isinstance(node, ast.ImportFrom):
                            if node.module:
                                module = node.module.split('.')[0]
                                if self._is_third_party(module):
                                    self.dependencies.add(module)
                                    self._add_source(module, str(py_file))
                except SyntaxError:
                    # If AST parsing fails (Python 2 syntax), use regex
                    self._parse_imports_regex(content, py_file)

            except Exception as e:
                print(f"    Warning: Could not parse {py_file}: {e}")

    def _parse_imports_regex(self, content: str, file_path: Path):
        """Parse imports using regex when AST fails."""
        import_patterns = [
            r'^\s*import\s+([a-zA-Z_][a-zA-Z0-9_]*)',
            r'^\s*from\s+([a-zA-Z_][a-zA-Z0-9_]*)\s+import',
        ]

        for line in content.split('\n'):
            for pattern in import_patterns:
                match = re.match(pattern, line)
                if match:
                    module = match.group(1)
                    if self._is_third_party(module):
                        self.dependencies.add(module)
                        self._add_source(module, str(file_path))

    def _is_third_party(self, module: str) -> bool:
        """Determine if a module is third-party (not stdlib or local)."""
        # Check against known stdlib modules
        if module in self.STDLIB_MODULES_PY2:
            return False

        # Check if it's a local module (exists as file in project)
        if (self.directory / f"{module}.py").exists():
            return False
        if (self.directory / module / "__init__.py").exists():
            return False

        # Assume it's third-party
        return True

    def _add_source(self, package: str, source: str):
        """Track where each dependency was found."""
        if package not in self.import_sources:
            self.import_sources[package] = []
        if source not in self.import_sources[package]:
            self.import_sources[package].append(source)


class PyPIChecker:
    """Checks PyPI for Python 3 compatibility of packages."""

    PYPI_JSON_API = "https://pypi.org/pypi/{package}/json"

    def __init__(self, rate_limit: float = 0.5):
        self.rate_limit = rate_limit  # seconds between requests
        self.last_request_time = 0

    def check_package(self, package_name: str) -> Dict:
        """Check if a package supports Python 3."""
        # Rate limiting
        elapsed = time.time() - self.last_request_time
        if elapsed < self.rate_limit:
            time.sleep(self.rate_limit - elapsed)

        try:
            url = self.PYPI_JSON_API.format(package=package_name)
            req = request.Request(url)
            req.add_header('User-Agent', 'Python2to3-Analyzer/1.0')

            self.last_request_time = time.time()

            with request.urlopen(req, timeout=10) as response:
                data = json.loads(response.read().decode('utf-8'))

            return self._analyze_package_data(data)

        except HTTPError as e:
            if e.code == 404:
                return {
                    'status': 'not_found',
                    'message': 'Package not found on PyPI',
                    'py3_support': False
                }
            return {
                'status': 'error',
                'message': f'HTTP error {e.code}',
                'py3_support': False
            }
        except URLError as e:
            return {
                'status': 'error',
                'message': f'Network error: {e.reason}',
                'py3_support': False
            }
        except Exception as e:
            return {
                'status': 'error',
                'message': str(e),
                'py3_support': False
            }

    def _analyze_package_data(self, data: Dict) -> Dict:
        """Analyze PyPI JSON data for Python 3 support."""
        info = data.get('info', {})

        # Get classifiers
        classifiers = info.get('classifiers', [])

        # Check for Python 3 classifiers
        py3_classifiers = [c for c in classifiers if 'Programming Language :: Python :: 3' in c]
        py2_only = any('Programming Language :: Python :: 2 :: Only' in c for c in classifiers)

        # Get requires_python field
        requires_python = info.get('requires_python', '')

        # Determine Python 3 support
        py3_support = False
        details = []

        if py3_classifiers:
            py3_support = True
            py3_versions = [c.split('::')[-1].strip() for c in py3_classifiers]
            details.append(f"Supports Python {', '.join(py3_versions)}")

        if py2_only:
            py3_support = False
            details.append("Marked as Python 2 only")

        if requires_python:
            details.append(f"Requires: {requires_python}")
            # Simple check for Python 3 in requires_python
            if '3' in requires_python and not py2_only:
                py3_support = True

        # If no explicit Python version info, it might still work
        if not py3_classifiers and not py2_only and not requires_python:
            details.append("No explicit Python version information")

        return {
            'status': 'success',
            'py3_support': py3_support,
            'name': info.get('name', ''),
            'version': info.get('version', ''),
            'summary': info.get('summary', ''),
            'classifiers': py3_classifiers,
            'requires_python': requires_python,
            'details': details,
            'home_page': info.get('home_page', ''),
            'package_url': info.get('package_url', '')
        }


class ReportGenerator:
    """Generate reports of the analysis results."""

    def __init__(self, dependencies: Set[str], import_sources: Dict[str, List[str]]):
        self.dependencies = sorted(dependencies)
        self.import_sources = import_sources
        self.results: Dict[str, Dict] = {}

    def check_all_packages(self) -> Dict[str, Dict]:
        """Check all dependencies against PyPI."""
        checker = PyPIChecker()

        print(f"\nChecking {len(self.dependencies)} packages on PyPI...\n")

        for i, package in enumerate(self.dependencies, 1):
            print(f"[{i}/{len(self.dependencies)}] Checking {package}...", end=' ')
            result = checker.check_package(package)
            self.results[package] = result

            if result['status'] == 'success':
                if result['py3_support']:
                    print("✓ Python 3 supported")
                else:
                    print("✗ No Python 3 support")
            else:
                print(f"! {result['message']}")

        return self.results

    def generate_report(self, output_format: str = 'text') -> str:
        """Generate a formatted report."""
        if output_format == 'json':
            return self._generate_json_report()
        else:
            return self._generate_text_report()

    def _generate_text_report(self) -> str:
        """Generate a human-readable text report."""
        lines = []
        lines.append("=" * 80)
        lines.append("Python 2 to Python 3 Dependency Analysis Report")
        lines.append("=" * 80)
        lines.append("")

        # Summary
        total = len(self.dependencies)
        supported = sum(1 for r in self.results.values() if r.get('py3_support'))
        not_supported = sum(1 for r in self.results.values()
                           if r.get('status') == 'success' and not r.get('py3_support'))
        not_found = sum(1 for r in self.results.values() if r.get('status') == 'not_found')
        errors = sum(1 for r in self.results.values() if r.get('status') == 'error')

        lines.append("SUMMARY:")
        lines.append(f"  Total dependencies found: {total}")
        lines.append(f"  Python 3 supported: {supported} ({supported*100//total if total else 0}%)")
        lines.append(f"  No Python 3 support: {not_supported}")
        lines.append(f"  Not found on PyPI: {not_found}")
        lines.append(f"  Errors: {errors}")
        lines.append("")

        # Python 3 supported packages
        lines.append("=" * 80)
        lines.append(f"PACKAGES WITH PYTHON 3 SUPPORT ({supported}):")
        lines.append("=" * 80)
        for package in self.dependencies:
            result = self.results.get(package, {})
            if result.get('py3_support'):
                lines.append(f"\n✓ {package}")
                if result.get('version'):
                    lines.append(f"    Latest version: {result['version']}")
                if result.get('summary'):
                    lines.append(f"    Description: {result['summary']}")
                for detail in result.get('details', []):
                    lines.append(f"    {detail}")
                sources = self.import_sources.get(package, [])
                if sources:
                    lines.append(f"    Found in: {', '.join(sources[:3])}")
                    if len(sources) > 3:
                        lines.append(f"              ... and {len(sources) - 3} more files")

        # Packages without Python 3 support
        lines.append("\n" + "=" * 80)
        lines.append(f"PACKAGES WITHOUT PYTHON 3 SUPPORT ({not_supported}):")
        lines.append("=" * 80)
        for package in self.dependencies:
            result = self.results.get(package, {})
            if result.get('status') == 'success' and not result.get('py3_support'):
                lines.append(f"\n✗ {package}")
                if result.get('version'):
                    lines.append(f"    Latest version: {result['version']}")
                for detail in result.get('details', []):
                    lines.append(f"    {detail}")
                sources = self.import_sources.get(package, [])
                if sources:
                    lines.append(f"    Found in: {', '.join(sources[:3])}")

        # Not found packages
        if not_found > 0:
            lines.append("\n" + "=" * 80)
            lines.append(f"PACKAGES NOT FOUND ON PYPI ({not_found}):")
            lines.append("=" * 80)
            for package in self.dependencies:
                result = self.results.get(package, {})
                if result.get('status') == 'not_found':
                    lines.append(f"\n? {package}")
                    lines.append(f"    Status: Not found on PyPI (may be renamed or internal)")
                    sources = self.import_sources.get(package, [])
                    if sources:
                        lines.append(f"    Found in: {', '.join(sources[:3])}")

        # Errors
        if errors > 0:
            lines.append("\n" + "=" * 80)
            lines.append(f"ERRORS ({errors}):")
            lines.append("=" * 80)
            for package in self.dependencies:
                result = self.results.get(package, {})
                if result.get('status') == 'error':
                    lines.append(f"\n! {package}")
                    lines.append(f"    Error: {result.get('message', 'Unknown error')}")

        lines.append("\n" + "=" * 80)
        return "\n".join(lines)

    def _generate_json_report(self) -> str:
        """Generate a JSON report."""
        report = {
            'summary': {
                'total_dependencies': len(self.dependencies),
                'python3_supported': sum(1 for r in self.results.values() if r.get('py3_support')),
                'not_supported': sum(1 for r in self.results.values()
                                    if r.get('status') == 'success' and not r.get('py3_support')),
                'not_found': sum(1 for r in self.results.values() if r.get('status') == 'not_found'),
                'errors': sum(1 for r in self.results.values() if r.get('status') == 'error')
            },
            'dependencies': {}
        }

        for package in self.dependencies:
            result = self.results.get(package, {})
            report['dependencies'][package] = {
                **result,
                'sources': self.import_sources.get(package, [])
            }

        return json.dumps(report, indent=2)


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description='Analyze Python 2 projects for Python 3 dependency compatibility',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s /path/to/python2/project
  %(prog)s /path/to/python2/project --output report.txt
  %(prog)s /path/to/python2/project --format json --output report.json
        """
    )

    parser.add_argument(
        'directory',
        help='Directory containing Python 2 project to analyze'
    )

    parser.add_argument(
        '-o', '--output',
        help='Output file for the report (default: print to stdout)',
        default=None
    )

    parser.add_argument(
        '-f', '--format',
        choices=['text', 'json'],
        default='text',
        help='Output format (default: text)'
    )

    args = parser.parse_args()

    # Check if directory exists
    if not os.path.isdir(args.directory):
        print(f"Error: Directory not found: {args.directory}", file=sys.stderr)
        return 1

    # Analyze dependencies
    analyzer = DependencyAnalyzer(args.directory)
    dependencies = analyzer.analyze()

    if not dependencies:
        print("\nNo third-party dependencies found.")
        return 0

    print(f"\nFound {len(dependencies)} unique third-party dependencies:")
    for dep in sorted(dependencies):
        print(f"  - {dep}")

    # Check PyPI and generate report
    reporter = ReportGenerator(dependencies, analyzer.import_sources)
    reporter.check_all_packages()
    report = reporter.generate_report(args.format)

    # Output report
    if args.output:
        with open(args.output, 'w', encoding='utf-8') as f:
            f.write(report)
        print(f"\nReport saved to: {args.output}")
    else:
        print("\n" + report)

    return 0


if __name__ == '__main__':
    sys.exit(main())
