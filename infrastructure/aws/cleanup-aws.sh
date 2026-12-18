#!/usr/bin/env bash
set -euo pipefail

STACK_NAME="${1:-wintershift-foundation}"
REGION="${AWS_REGION:-ap-south-1}"

echo "Checking current AWS identity before cleanup..."
aws sts get-caller-identity --region "$REGION"
echo "To remove all WinterShift AWS foundation resources and stop charges, run:"
echo "aws cloudformation delete-stack --stack-name $STACK_NAME --region $REGION"
