# Python 2 to Python 3 Dependency Analyzer

A tool that analyzes Python 2 projects to identify third-party dependencies and checks their Python 3 compatibility via PyPI.

## Features

- Scans Python 2 project directories for dependencies from multiple sources:
  - `requirements.txt` files
  - `setup.py` install_requires
  - Import statements in all `.py` files
- Queries PyPI to check Python 3 support for each dependency
- Generates detailed reports showing:
  - Which packages support Python 3
  - Which packages don't have Python 3 support
  - Package versions and metadata
  - Where each dependency is used in your project
- Supports both text and JSON output formats

## Requirements

- Python 3.6 or higher
- Internet connection (to query PyPI)
- No external dependencies required (uses only Python standard library)

## Installation

Simply download the script:

```bash
curl -O https://raw.githubusercontent.com/yourusername/py2-to-py3-analyzer/main/py2_to_py3_analyzer.py
chmod +x py2_to_py3_analyzer.py
```

Or clone and use directly:

```bash
git clone https://github.com/yourusername/py2-to-py3-analyzer.git
cd py2-to-py3-analyzer
python3 py2_to_py3_analyzer.py /path/to/python2/project
```

## Usage

### Basic Usage

Analyze a Python 2 project directory:

```bash
python3 py2_to_py3_analyzer.py /path/to/python2/project
```

### Save Report to File

```bash
python3 py2_to_py3_analyzer.py /path/to/python2/project --output report.txt
```

### JSON Output Format

```bash
python3 py2_to_py3_analyzer.py /path/to/python2/project --format json --output report.json
```

### Command-line Options

```
usage: py2_to_py3_analyzer.py [-h] [-o OUTPUT] [-f {text,json}] directory

positional arguments:
  directory             Directory containing Python 2 project to analyze

optional arguments:
  -h, --help            show this help message and exit
  -o OUTPUT, --output OUTPUT
                        Output file for the report (default: print to stdout)
  -f {text,json}, --format {text,json}
                        Output format (default: text)
```

## How It Works

### 1. Dependency Discovery

The tool finds dependencies from three sources:

- **Requirements files**: Parses `requirements.txt` and similar files
- **Setup files**: Extracts dependencies from `setup.py` install_requires
- **Import statements**: Scans all `.py` files and parses import statements

### 2. Third-party Detection

The analyzer filters out:
- Python 2 standard library modules
- Local project modules
- Built-in modules

### 3. PyPI Analysis

For each dependency, the tool:
- Queries the PyPI JSON API
- Checks package classifiers for Python 3 support
- Examines the `requires_python` field
- Identifies Python 2-only packages

### 4. Report Generation

The tool generates a comprehensive report showing:
- Summary statistics
- Packages with Python 3 support
- Packages without Python 3 support
- Packages not found on PyPI
- Where each package is used in your codebase

## Example Output

```
================================================================================
Python 2 to Python 3 Dependency Analysis Report
================================================================================

SUMMARY:
  Total dependencies found: 25
  Python 3 supported: 20 (80%)
  No Python 3 support: 3
  Not found on PyPI: 2
  Errors: 0

================================================================================
PACKAGES WITH PYTHON 3 SUPPORT (20):
================================================================================

✓ requests
    Latest version: 2.31.0
    Description: Python HTTP for Humans.
    Supports Python 3.7, 3.8, 3.9, 3.10, 3.11
    Found in: src/api/client.py, src/utils/http.py

✓ numpy
    Latest version: 1.24.3
    Description: Fundamental package for array computing in Python
    Supports Python 3.8, 3.9, 3.10, 3.11
    Found in: src/data/processor.py

================================================================================
PACKAGES WITHOUT PYTHON 3 SUPPORT (3):
================================================================================

✗ some-old-package
    Latest version: 1.2.3
    Marked as Python 2 only
    Found in: src/legacy/module.py
```

## JSON Output Format

When using `--format json`, the output structure is:

```json
{
  "summary": {
    "total_dependencies": 25,
    "python3_supported": 20,
    "not_supported": 3,
    "not_found": 2,
    "errors": 0
  },
  "dependencies": {
    "requests": {
      "status": "success",
      "py3_support": true,
      "name": "requests",
      "version": "2.31.0",
      "summary": "Python HTTP for Humans.",
      "classifiers": ["Programming Language :: Python :: 3.7", ...],
      "requires_python": ">=3.7",
      "sources": ["src/api/client.py", "src/utils/http.py"]
    }
  }
}
```

## Limitations

- **Python 2 syntax**: The tool can handle most Python 2 syntax issues, but very complex or malformed code might be skipped
- **Dynamic imports**: Only static import statements are detected (no `__import__()` or `importlib`)
- **Rate limiting**: The tool includes basic rate limiting for PyPI queries (0.5s between requests)
- **Stdlib detection**: The list of Python 2 stdlib modules is comprehensive but may not be exhaustive

## Use Cases

- **Migration planning**: Assess how much work is needed to migrate to Python 3
- **Dependency audit**: Understand what third-party packages your project uses
- **Compatibility check**: Identify problematic dependencies before starting migration
- **Documentation**: Generate reports for stakeholders about migration feasibility

## Contributing

Contributions are welcome! Areas for improvement:

- Expand Python 2 standard library module list
- Add support for detecting alternative Python 3 packages (e.g., urllib2 → urllib)
- Improve parsing of complex requirements files
- Add caching to avoid re-querying PyPI
- Support for pipenv and poetry dependency files

## License

MIT License
