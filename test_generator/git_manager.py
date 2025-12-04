"""Git operations and PR creation module."""
import subprocess
import os
from pathlib import Path
from typing import Dict, Any, List, Optional
import git
from git import Repo


class GitManager:
    """Manages Git operations for test generation."""
    
    def __init__(self, repo_path: str):
        """Initialize Git manager."""
        self.repo_path = Path(repo_path)
        try:
            self.repo = Repo(self.repo_path)
        except git.InvalidGitRepositoryError:
            raise ValueError(f"{repo_path} is not a valid Git repository")
    
    def create_branch(self, branch_name: str) -> bool:
        """
        Create a new branch for test changes.
        
        Args:
            branch_name: Name of the branch to create
            
        Returns:
            True if successful, False otherwise
        """
        try:
            # Check if branch already exists
            if branch_name in [b.name for b in self.repo.branches]:
                print(f"Branch {branch_name} already exists. Switching to it.")
                self.repo.git.checkout(branch_name)
                return True
            
            # Create and checkout new branch
            self.repo.git.checkout('-b', branch_name)
            print(f"Created and switched to branch: {branch_name}")
            return True
            
        except Exception as e:
            print(f"Error creating branch: {e}")
            return False
    
    def add_files(self, file_paths: List[str]) -> bool:
        """
        Add files to Git staging area.
        
        Args:
            file_paths: List of file paths to add
            
        Returns:
            True if successful, False otherwise
        """
        try:
            for file_path in file_paths:
                self.repo.index.add([file_path])
            print(f"Added {len(file_paths)} files to staging area")
            return True
        except Exception as e:
            print(f"Error adding files: {e}")
            return False
    
    def commit_changes(self, message: str) -> bool:
        """
        Commit staged changes.
        
        Args:
            message: Commit message
            
        Returns:
            True if successful, False otherwise
        """
        try:
            if not self.repo.index.diff("HEAD"):
                print("No changes to commit")
                return False
            
            self.repo.index.commit(message)
            print(f"Committed changes: {message}")
            return True
        except Exception as e:
            print(f"Error committing changes: {e}")
            return False
    
    def push_branch(self, branch_name: str) -> bool:
        """
        Push branch to remote.
        
        Args:
            branch_name: Name of the branch to push
            
        Returns:
            True if successful, False otherwise
        """
        try:
            origin = self.repo.remote('origin')
            origin.push(branch_name)
            print(f"Pushed branch {branch_name} to remote")
            return True
        except Exception as e:
            print(f"Error pushing branch: {e}")
            return False
    
    def get_repo_info(self) -> Dict[str, str]:
        """
        Get repository information for PR creation.
        
        Returns:
            Dictionary with owner and repo name
        """
        try:
            remote_url = self.repo.remote('origin').url
            
            # Parse GitHub URL
            if 'github.com' in remote_url:
                # Handle both SSH and HTTPS URLs
                if remote_url.startswith('git@'):
                    # SSH: git@github.com:owner/repo.git
                    parts = remote_url.split(':')[1].replace('.git', '').split('/')
                else:
                    # HTTPS: https://github.com/owner/repo.git
                    parts = remote_url.replace('https://', '').replace('http://', '').replace('.git', '').split('/')[-2:]
                
                return {
                    "owner": parts[0],
                    "repo": parts[1]
                }
        except Exception as e:
            print(f"Error getting repo info: {e}")
        
        return {"owner": "", "repo": ""}
    
    def get_current_branch(self) -> str:
        """Get name of current branch."""
        return self.repo.active_branch.name
    
    def has_uncommitted_changes(self) -> bool:
        """Check if there are uncommitted changes."""
        return len(self.repo.index.diff(None)) > 0 or len(self.repo.untracked_files) > 0


class PRCreator:
    """Creates pull requests on GitHub."""
    
    def __init__(self, github_token: Optional[str] = None):
        """
        Initialize PR creator.
        
        Args:
            github_token: GitHub personal access token
        """
        self.github_token = github_token or os.getenv("GITHUB_TOKEN")
    
    def create_pr(
        self,
        owner: str,
        repo: str,
        title: str,
        body: str,
        head_branch: str,
        base_branch: str = "main"
    ) -> Dict[str, Any]:
        """
        Create a pull request using GitHub CLI.
        
        Args:
            owner: Repository owner
            repo: Repository name
            title: PR title
            body: PR description
            head_branch: Branch with changes
            base_branch: Target branch (default: main)
            
        Returns:
            Dictionary with PR information or error
        """
        if not self.github_token:
            return {
                "success": False,
                "error": "GitHub token not provided. Set GITHUB_TOKEN environment variable."
            }
        
        try:
            # Use GitHub CLI to create PR
            cmd = [
                "gh", "pr", "create",
                "--repo", f"{owner}/{repo}",
                "--title", title,
                "--body", body,
                "--base", base_branch,
                "--head", head_branch
            ]
            
            env = os.environ.copy()
            env["GH_TOKEN"] = self.github_token
            
            process = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                env=env
            )
            
            if process.returncode == 0:
                pr_url = process.stdout.strip()
                return {
                    "success": True,
                    "pr_url": pr_url,
                    "message": f"Pull request created: {pr_url}"
                }
            else:
                return {
                    "success": False,
                    "error": process.stderr
                }
                
        except FileNotFoundError:
            return {
                "success": False,
                "error": "GitHub CLI (gh) not found. Please install it: https://cli.github.com/"
            }
        except Exception as e:
            return {
                "success": False,
                "error": f"Error creating PR: {str(e)}"
            }
    
    def create_pr_with_api(
        self,
        owner: str,
        repo: str,
        title: str,
        body: str,
        head_branch: str,
        base_branch: str = "main"
    ) -> Dict[str, Any]:
        """
        Create PR using GitHub API directly (fallback method).
        
        Args:
            owner: Repository owner
            repo: Repository name
            title: PR title
            body: PR description
            head_branch: Branch with changes
            base_branch: Target branch
            
        Returns:
            Dictionary with PR information or error
        """
        try:
            import requests
            
            url = f"https://api.github.com/repos/{owner}/{repo}/pulls"
            headers = {
                "Authorization": f"token {self.github_token}",
                "Accept": "application/vnd.github.v3+json"
            }
            data = {
                "title": title,
                "body": body,
                "head": head_branch,
                "base": base_branch
            }
            
            response = requests.post(url, headers=headers, json=data)
            
            if response.status_code == 201:
                pr_data = response.json()
                return {
                    "success": True,
                    "pr_url": pr_data["html_url"],
                    "pr_number": pr_data["number"],
                    "message": f"Pull request created: {pr_data['html_url']}"
                }
            else:
                return {
                    "success": False,
                    "error": f"API error: {response.status_code} - {response.text}"
                }
                
        except ImportError:
            return {
                "success": False,
                "error": "requests library not installed. Install with: pip install requests"
            }
        except Exception as e:
            return {
                "success": False,
                "error": f"Error creating PR via API: {str(e)}"
            }
