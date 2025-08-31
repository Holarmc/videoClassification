#!/bin/bash

PARENT_DIRECTORY="."

#create main directory
mkdir -p $PARENT_DIRECTORY/data/{raw,processed}
mkdir -p $PARENT_DIRECTORY/notebooks
mkdir -p $PARENT_DIRECTORY/src/{data,features,models,visualization}
mkdir -p $PARENT_DIRECTORY/tests
mkdir -p $PARENT_DIRECTORY/configs
mkdir -p $PARENT_DIRECTORY/outputs/{models,logs}


# Create empty __init__.py files in src and its subfolders
touch $PARENT_DIRECTORY/src/{data,features,models,visualization}/__init__.py


# Create empty files
touch $PARENT_DIRECTORY/{requirements.txt,environment.yml,README.md,.gitignore,setup.py}


# Try installing tree, silently; fallback if not installed
if ! command -v tree &> /dev/null; then
    echo "tree is not installed. Attempting to install..."
    if command -v apt &> /dev/null; then
        sudo apt install -y tree >/dev/null 2>&1 && echo "tree installed." || echo "Failed to install tree."
    else
        echo "tree not available. Consider installing it manually."
    fi
fi

# Display project folder structure
if command -v tree &> /dev/null; then
    tree $PARENT_DIRECTORY
else
    echo "Folder structure:"
    ls -F1 $PARENT_DIRECTORY
fi

#make it executable with 
#chmod +x SCRIPT_NAME.sh 

#run 
#./create_ml_project.sh 