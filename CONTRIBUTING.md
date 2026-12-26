# Contributing to Harmonic IoT Protocol

[![Language: PT](https://img.shields.io/badge/lang-PT-green.svg)](CONTRIBUTING.pt.md)
| **EN**

Thank you for your interest in contributing to the Harmonic IoT Protocol! This
document provides guidelines for contributing to this innovative communication
protocol project.

## Table of Contents

- [Code of Conduct](#code-of-conduct)
- [Getting Started](#getting-started)
- [How to Contribute](#how-to-contribute)
- [Development Process](#development-process)
- [Coding Standards](#coding-standards)
- [Testing Guidelines](#testing-guidelines)
- [Documentation](#documentation)
- [Community](#community)

## Code of Conduct

This project adheres to the
[Contributor Covenant Code of Conduct](CODE_OF_CONDUCT.md). By participating,
you are expected to uphold this code. Please report unacceptable behavior to
<guilhermemachado.ceo@hubstry.dev>.

## Getting Started

### Prerequisites

- Python 3.10+ and Node.js 24
- Git for version control
- Basic understanding of IoT protocols and signal processing

### Setting Up Development Environment

1. **Fork the repository**

   ```bash
   git clone https://github.com/your-username/harmonic-iot-protocol.git
   cd harmonic-iot-protocol
   ```

2. **Build the project**

   ```bash
   scripts/setup.sh
   ```

3. **Run tests**

   ```bash
   python3 -m unittest discover -s tests/python
   (cd server && npm test)
   ```

## How to Contribute

### Reporting Issues

Before creating an issue, please:

1. **Search existing issues** to avoid duplicates
2. **Use the issue templates** provided
3. **Provide detailed information** including:
   - Operating system and version
   - Compiler version
   - Steps to reproduce
   - Expected vs actual behavior
   - Relevant logs or error messages

### Suggesting Enhancements

Enhancement suggestions are welcome! Please:

1. **Use the feature request template**
2. **Explain the use case** and benefits
3. **Consider the mathematical foundations** of the harmonic protocol
4. **Discuss implementation feasibility**

### Contributing Code

1. **Create a feature branch**

   ```bash
   git checkout -b feature/your-feature-name
   ```

2. **Make your changes**
   - Follow coding standards
   - Add tests for new functionality
   - Update documentation as needed

3. **Commit your changes**

   ```bash
   git commit -m "feat: add harmonic channel validation"
   ```

4. **Push to your fork**

   ```bash
   git push origin feature/your-feature-name
   ```

5. **Create a Pull Request**
   - Use the PR template
   - Link related issues
   - Provide clear description of changes

## Development Process

### Branch Strategy

- `main`: Stable release branch
- `develop`: Integration branch for new features
- `feature/*`: Feature development branches
- `hotfix/*`: Critical bug fixes

### Commit Message Convention

We follow the [Conventional Commits](https://conventionalcommits.org/)
specification:

```text
<type>[optional scope]: <description>

[optional body]

[optional footer(s)]
```

**Types:**

- `feat`: New feature
- `fix`: Bug fix
- `docs`: Documentation changes
- `style`: Code style changes
- `refactor`: Code refactoring
- `test`: Adding or updating tests
- `chore`: Maintenance tasks

**Examples:**

```text
feat(harmonic): add frequency validation for f₀
fix(gateway): resolve FFT memory leak
docs(readme): update installation instructions
```

## Coding Standards

### Code guidelines

- **Follow the style of the file you edit** (Python, TypeScript)
- **Use meaningful names** and comment the reason, not the syntax
- **No dependency** when the standard library solves it
- **No simulated value shown as real**; the emulated channel is always labeled

### Documentation Standards

- **Document all public APIs**
- **Include mathematical formulas** where relevant
- **Provide usage examples**
- **Explain harmonic protocol concepts**

## Testing Guidelines

### Test Requirements

- **Unit tests** for all new functions
- **Integration tests** for protocol features
- **Performance tests** for critical paths
- **Documentation tests** for examples

### Test Structure

```python
import unittest

from hpg_core.omnigrid import compute_hn


class CardinalidadeH16(unittest.TestCase):
    def test_h16_tem_159_razoes(self):
        self.assertEqual(len(compute_hn(16)), 159)
```

## Documentation

### Documentation Types

1. **API Documentation**: In-code comments and headers
2. **User Guides**: Step-by-step tutorials
3. **Technical Specifications**: Mathematical foundations
4. **Examples**: Working code samples

### Bilingual Documentation

- **English**: Primary language for technical documentation
- **Portuguese**: Secondary language for accessibility
- **Maintain consistency** between language versions
- **Update both versions** when making changes

## Community

### Communication Channels

- **GitHub Issues**: Bug reports and feature requests
- **GitHub Discussions**: General questions and ideas
- **Email**: <guilhermemachado.ceo@hubstry.dev> for partnership inquiries

### Getting Help

1. **Check existing documentation** first
2. **Search closed issues** for similar problems
3. **Ask in GitHub Discussions** for general questions
4. **Create an issue** for bugs or specific problems

### Recognition

Contributors will be recognized in:

- **CONTRIBUTORS.md** file
- **Release notes** for significant contributions
- **Project documentation** for major features

## 📄 License

By contributing to this project, you agree that your contributions will be
licensed under the [Business Source License 1.1](LICENSE).

## 🙏 Acknowledgments

We appreciate all contributions, whether they're:

- Code improvements
- Bug reports
- Documentation enhancements
- Feature suggestions
- Community support

Thank you for helping make the Harmonic IoT Protocol better!

---

**Questions?** Feel free to reach out via GitHub issues or email:
<guilhermemachado.ceo@hubstry.dev>
