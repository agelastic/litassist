# LitAssist Installation Guide

Last updated: 02/06/2026

This guide provides comprehensive installation instructions for LitAssist, including multiple installation methods, configuration setup, and troubleshooting.

## Prerequisites

- **Python 3.11+**
- **Git** for cloning the repository
- **Homebrew** (macOS) or equivalent package manager
- **API Keys** for OpenRouter and Google CSE (provider-level BYOK keys, if used, are configured at OpenRouter, not in this project's config)

## Installation Methods

### Method 1: pipx Installation (Recommended)

pipx is the best way to install Python CLI applications globally while keeping them isolated.

```bash
# 1. Clone the repository
git clone https://github.com/agelastic/litassist.git
cd litassist

# 2. Install pipx (if not already installed)
brew install pipx

# 3. Install LitAssist globally
pipx install -e .

# 4. Install tiktoken for accurate token counting (required for large document handling)
pipx inject litassist tiktoken

# 5. Add pipx to PATH
pipx ensurepath

# 6. Reload shell configuration
source ~/.zshrc

# 7. Verify installation
which litassist
# Should show: /Users/USERNAME/.local/bin/litassist

litassist --help
```

**Benefits of pipx:**
- [Y] Global availability without virtual environment activation
- [Y] Isolated from system Python packages
- [Y] Easy updates with `pipx upgrade litassist`
- [Y] Clean uninstall with `pipx uninstall litassist`

### Method 2: Virtual Environment (Development)

For development work or if you prefer virtual environments:

```bash
# 1. Clone and navigate
git clone https://github.com/agelastic/litassist.git
cd litassist

# 2. Create virtual environment
python3 -m venv .venv
source .venv/bin/activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Install tiktoken for accurate token counting (required for large document handling)
pip install tiktoken

# 5. Install in editable mode
pip install -e .

# 6. Use locally
litassist --help
```

**Note:** With this method, you must activate the virtual environment each time you want to use LitAssist.

### Method 3: System Installation with pip

If pipx is not available:

```bash
# 1. Clone repository
git clone https://github.com/agelastic/litassist.git
cd litassist

# 2. Install system-wide (may require --break-system-packages flag)
pip3 install --user -e . --break-system-packages

# 3. Install tiktoken for accurate token counting (required for large document handling)
pip3 install --user tiktoken

# 4. Add user bin to PATH
echo 'export PATH="$HOME/.local/bin:$PATH"' >> ~/.zshrc
source ~/.zshrc

# 5. Verify installation
which litassist
```

## Configuration Setup

### Required API Keys

LitAssist requires API keys for external services. Set these up in `config.yaml`:

```bash
# Navigate to LitAssist directory
cd /path/to/litassist

# Copy template to create config
cp config.yaml.template config.yaml

# Edit with your API keys
nano config.yaml
```

**Required Services:**

1. **OpenRouter** - Sole API gateway for all LLM access (Claude, GPT, Gemini, Grok)
   - Get key at: https://openrouter.ai/
   - Used for: All text generation commands
   - To run calls on your own provider keys (BYOK), add them at
     https://openrouter.ai/settings/integrations -- not in this project's
     config.yaml.

2. **Google Custom Search** - For case law lookup
   - Get API key: https://developers.google.com/custom-search/v1/overview
   - Create CSE: https://cse.google.com/
   - Used for: `lookup` command

### Configuration Location

For global usage after pipx installation, copy your config to a standard location:

```bash
# Create config directory
mkdir -p ~/.config/litassist

# Copy your configured config.yaml
cp config.yaml ~/.config/litassist/

# Now you can use litassist from any directory!
```

LitAssist checks for config.yaml in this order:
1. `LITASSIST_CONFIG` environment variable (if set, uses that path directly)
2. `~/.config/litassist/config.yaml` (the standard location)

### Verify Configuration

```bash
# Check config location
python3 -c "from litassist.config import CONFIG; print('Config location:', CONFIG.config_path)"

# Should output: Config location: /path/to/litassist/config.yaml
```

## Large Document Handling and Token Counting

LitAssist uses chunk-based processing for large documents (50k token chunks) and tiktoken for accurate token counting. If a research file exceeds 128k tokens, a warning is displayed and processing may be truncated or chunked. CLI output includes file, word, and token counts for research/context files.

## Usage Examples

Once installed, LitAssist works from any directory:

```bash
# Document analysis
cd ~/legal-projects/case-2024/
litassist digest contract.pdf --mode summary
# Creates: ./outputs/digest_summary_*.md

# Case law research
litassist lookup "adverse possession Australia"
# Creates: ./outputs/lookup_*.md

# Fact extraction
litassist extractfacts witness_statement.pdf
# Creates: ./outputs/extractfacts_*.md

# Strategy development
litassist brainstorm case_facts.md --side plaintiff --area civil
# Creates: ./outputs/brainstorm_*.md

# Document drafting
litassist draft bundle.pdf "motion to dismiss"
# Creates: ./outputs/draft_*.md
```

## Directory Structure

LitAssist creates this structure in your working directory:

```
your-project-directory/
├── outputs/              # Command output files
│   ├── digest_*.txt
│   ├── lookup_*.txt
│   ├── brainstorm_*.txt
│   ├── draft_*.txt
│   └── strategy_*.txt
├── logs/                 # Audit logs (LLM calls, verification)
│   ├── task_event_*.md
│   └── citation_verification_*.md
└── your-documents.pdf    # Your input files
```

## Updates and Maintenance

### Updating LitAssist

**With pipx:**
```bash
cd /path/to/litassist
git pull origin master
pipx install -e . --force
```

**With virtual environment:**
```bash
cd /path/to/litassist
git pull origin master
source .venv/bin/activate
pip install -e . --upgrade
```

### Managing Dependencies

LitAssist dependencies are managed in `requirements.txt`. To update:

```bash
cd /path/to/litassist
pip install -r requirements.txt --upgrade
```

## Troubleshooting

### Command Not Found

**Problem:** `litassist: command not found`

**Solutions:**
```bash
# Check if pipx PATH is set
pipx ensurepath
source ~/.zshrc

# Verify installation
which litassist
pipx list

# Reinstall if necessary
pipx uninstall litassist
pipx install -e /path/to/litassist
```

### Configuration Issues

**Problem:** "config.yaml not found" errors

**Solutions:**
```bash
# Check where LitAssist looks for config
python3 -c "from litassist.config import CONFIG; print('Config location:', CONFIG.config_path)" 2>/dev/null || echo "No config found"

# Create config in correct location
cd /path/to/litassist
cp config.yaml.template config.yaml
nano config.yaml

# Verify config loads
python3 -c "from litassist.config import CONFIG; print('[Y] Config loaded from:', CONFIG.config_path)"
```

**Common Mistake:** Creating `config.yaml` in project directories. The config must be in `~/.config/litassist/` or specified via the `LITASSIST_CONFIG` environment variable.

### Permission Issues

**Problem:** Permission denied or installation failures

**Solutions:**
```bash
# For pipx installation issues
brew install pipx --force

# For pip installation issues
pip3 install --user -e . --break-system-packages

# For file permission issues (if running from source)
chmod +x litassist/cli.py
```

### Virtual Environment Issues

**Problem:** LitAssist only works when virtual environment is activated

**Solution:** Use pipx installation instead:
```bash
deactivate  # Exit virtual environment
pipx install -e /path/to/litassist
pipx ensurepath
source ~/.zshrc
```

### API Connection Issues

**Problem:** API authentication or connection failures

**Solutions:**
```bash
# Test API connectivity
litassist test

# Check API key format in config.yaml
# Ensure no extra spaces or quotes around keys

# Verify internet connection and API service status
```

## Advanced Configuration

### Environment Variables

Override config file location:
```bash
export LITASSIST_CONFIG=/path/to/custom/config.yaml
litassist lookup "test query"
```

### Shell Integration

Add helpful aliases to `~/.zshrc`:
```bash
# Shortcuts
alias lit='litassist'
alias litdig='litassist digest'
alias litlook='litassist lookup'
alias litfacts='litassist extractfacts'

# Quick project setup
legal-project() {
    mkdir -p "$1" && cd "$1"
    echo "LitAssist ready in $(pwd)"
}
```

## Uninstallation

### Remove pipx Installation
```bash
pipx uninstall litassist
```

### Remove pip Installation
```bash
pip3 uninstall litassist
```

### Clean Up Configuration
```bash
# Remove config (optional - keeps your API keys)
rm /path/to/litassist/config.yaml

# Remove logs from projects (optional)
find ~ -name "logs" -type d -exec rm -rf {} + 2>/dev/null
```

## Getting Help

- **Command help:** `litassist --help` or `litassist <command> --help`
- **User guide:** See [LitAssist_User_Guide.md](/docs/user/LitAssist_User_Guide.md)
- **Configuration:** See `config.yaml.template` for all options
- **Issues:** Report bugs at https://github.com/agelastic/litassist/issues

## Security Notes

- Keep `config.yaml` secure - it contains your API keys
- Never commit `config.yaml` to version control
- Use project-specific billing accounts if working with multiple clients
- Regularly rotate API keys for security
