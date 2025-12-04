#!/bin/bash

# Setup script for Auto Test Generator

set -e

echo "╔════════════════════════════════════════════════════════╗"
echo "║     Auto Test Generator - Setup Script                ║"
echo "╚════════════════════════════════════════════════════════╝"
echo ""

# Check Python version
echo "🐍 Checking Python version..."
PYTHON_VERSION=$(python --version 2>&1 | awk '{print $2}')
REQUIRED_VERSION="3.8"

if [ "$(printf '%s\n' "$REQUIRED_VERSION" "$PYTHON_VERSION" | sort -V | head -n1)" != "$REQUIRED_VERSION" ]; then
    echo "❌ Python $REQUIRED_VERSION or higher is required. Found: $PYTHON_VERSION"
    exit 1
fi
echo "✅ Python $PYTHON_VERSION"

# Check AWS CLI
echo ""
echo "☁️  Checking AWS CLI..."
if ! command -v aws &> /dev/null; then
    echo "❌ AWS CLI not found. Please install it: https://aws.amazon.com/cli/"
    exit 1
fi
AWS_VERSION=$(aws --version 2>&1 | awk '{print $1}')
echo "✅ $AWS_VERSION"

# Check AWS credentials
echo ""
echo "🔑 Checking AWS credentials..."
if aws sts get-caller-identity &> /dev/null; then
    ACCOUNT_ID=$(aws sts get-caller-identity --query Account --output text)
    echo "✅ AWS credentials configured (Account: $ACCOUNT_ID)"
else
    echo "⚠️  AWS credentials not configured. Run: aws configure"
fi

# Check GitHub CLI (optional)
echo ""
echo "🐙 Checking GitHub CLI (optional)..."
if command -v gh &> /dev/null; then
    GH_VERSION=$(gh --version 2>&1 | head -n1)
    echo "✅ $GH_VERSION"
else
    echo "⚠️  GitHub CLI not found (optional for PR creation)"
    echo "   Install from: https://cli.github.com/"
fi

# Install Python dependencies
echo ""
echo "📦 Installing Python dependencies..."

# Check if we're in a virtual environment
if [ -z "$VIRTUAL_ENV" ]; then
    echo "⚠️  Not in a virtual environment"
    echo "   Creating virtual environment..."
    python3 -m venv venv
    source venv/bin/activate
    echo "✅ Virtual environment created and activated"
fi

pip install -r requirements.txt
echo "✅ Dependencies installed"

# Create .testignore if it doesn't exist
echo ""
echo "📝 Setting up .testignore..."
cd ..
if [ ! -f .testignore ]; then
    cp test_generator/.testignore .testignore
    echo "✅ Created .testignore file"
else
    echo "ℹ️  .testignore already exists"
fi
cd test_generator

# Check Bedrock access
echo ""
echo "🤖 Checking AWS Bedrock access..."
if aws bedrock list-foundation-models --region us-east-1 &> /dev/null; then
    echo "✅ AWS Bedrock accessible"
    
    # Check if Claude models are available
    CLAUDE_COUNT=$(aws bedrock list-foundation-models --region us-east-1 \
        --query 'modelSummaries[?contains(modelId, `anthropic.claude`)].modelId' \
        --output text | wc -w)
    
    if [ "$CLAUDE_COUNT" -gt 0 ]; then
        echo "✅ Claude models available ($CLAUDE_COUNT models)"
    else
        echo "⚠️  No Claude models found. Request access in AWS Bedrock console."
    fi
else
    echo "⚠️  Cannot access AWS Bedrock. Check permissions and region."
fi

# Check environment variables
echo ""
echo "🔧 Checking environment variables..."
if [ -z "$AWS_REGION" ]; then
    echo "⚠️  AWS_REGION not set (will use default: us-east-1)"
else
    echo "✅ AWS_REGION=$AWS_REGION"
fi

if [ -z "$GITHUB_TOKEN" ]; then
    echo "⚠️  GITHUB_TOKEN not set (PR creation will be disabled)"
    echo "   Create token at: https://github.com/settings/tokens"
else
    echo "✅ GITHUB_TOKEN set"
fi

# Summary
echo ""
echo "╔════════════════════════════════════════════════════════╗"
echo "║                  Setup Complete!                       ║"
echo "╚════════════════════════════════════════════════════════╝"
echo ""
echo "Next steps:"
echo ""
echo "1. Ensure AWS Bedrock access to Claude models:"
echo "   → https://console.aws.amazon.com/bedrock"
echo ""
echo "2. Set environment variables (optional):"
echo "   export AWS_REGION=us-east-1"
echo "   export GITHUB_TOKEN=ghp_your_token"
echo ""
echo "3. Run the test generator:"
echo "   python -m test_generator.cli"
echo ""
echo "4. Or try the examples:"
echo "   python -m test_generator.examples"
echo ""
echo "For help:"
echo "   python -m test_generator.cli --help"
echo ""
