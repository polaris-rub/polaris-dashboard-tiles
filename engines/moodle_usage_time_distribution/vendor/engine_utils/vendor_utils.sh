#!/bin/bash
set -e  # Exit immediately on error

# Configuration variables
REMOTE_NAME="engine-utils"
REMOTE_URL="git@git.rwth-aachen.de:rwthanalytics/dynexite-dashboard/engine-utils.git"
BRANCH="master"
TARGET_DIR="vendor/engine_utils"

# Check for uncommitted changes and prevent update if any are detected
if ! git diff-index --quiet HEAD --; then
    echo "Error: Uncommitted changes detected. Please commit or stash them before updating vendor dependencies."
    exit 1
fi

# Add remote if it does not exist
if ! git remote | grep -q "^${REMOTE_NAME}$"; then
    echo "Adding remote '${REMOTE_NAME}'..."
    git remote add ${REMOTE_NAME} ${REMOTE_URL}
fi

echo "Fetching from remote '${REMOTE_NAME}'..."
git fetch ${REMOTE_NAME}

# Get the commit hash from the remote branch
COMMIT_HASH=$(git rev-parse ${REMOTE_NAME}/${BRANCH})
echo "Vendoring repository from ${REMOTE_URL} at commit ${COMMIT_HASH}..."

# Retrieve additional commit details from the remote commit
COMMIT_MSG=$(git show -s --format='%s' ${COMMIT_HASH})
COMMIT_AUTHOR=$(git show -s --format='%an' ${COMMIT_HASH})
COMMIT_DATE=$(git show -s --format='%ci' ${COMMIT_HASH})

# Create a temporary directory for extraction
TEMP_DIR=$(mktemp -d)

# Archive the remote repository and extract to the temporary directory
git archive ${REMOTE_NAME}/${BRANCH} | tar -x -C ${TEMP_DIR}

# Create a vendoring info file in the temporary directory with additional details
{
    echo "# Vendored from: ${REMOTE_URL}"
    echo "# Commit: ${COMMIT_HASH}"
    echo "# Commit Message: ${COMMIT_MSG}"
    echo "# Commit Author: ${COMMIT_AUTHOR}"
    echo "# Commit Date: ${COMMIT_DATE}"
    echo "# Branch: ${BRANCH}"
    echo "# Vendoring Date (UTC): $(date -u)"
    echo "# Vendor Folder: ${TARGET_DIR}"
    echo "# Do not edit directly; update via vendor_utils.sh"
} > ${TEMP_DIR}/VENDORED_INFO.txt


# Remove any existing target directory and recreate it
rm -rf ${TARGET_DIR}
mkdir -p ${TARGET_DIR}

# Copy all archived files (including VENDORED_INFO.txt) into the target directory
cp -r ${TEMP_DIR}/* ${TARGET_DIR}/

# Remove the temporary directory
rm -rf ${TEMP_DIR}

# Stage the updated vendored files
git add ${TARGET_DIR}

# Auto-commit changes if any are staged, including additional commit details in the commit message
if ! git diff --cached --quiet; then
    git commit -m "chore: Update vendored ${TARGET_DIR} to commit ${COMMIT_HASH}

     Message: ${COMMIT_MSG} by ${COMMIT_AUTHOR} on ${COMMIT_DATE}" ${TARGET_DIR}
    echo "Auto-commit successful for ${TARGET_DIR}."
else
    echo "No changes detected in ${TARGET_DIR}."
fi

echo "Vendoring complete."
