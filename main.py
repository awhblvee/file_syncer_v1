import subprocess

def run_git(args, cwd):
    command = ["git"] + args
    run = subprocess.run(command, cwd=cwd, capture_output=True, text=True)
    if run.returncode != 0:
        return (False, run.stderr)
    else:
        return (True, run.stdout)

def init_folder(folder):
    list_cmd = [["init"], ["branch", "-M", "main"], ["add", "-A"], ["commit", "-m", "Initial sync"]]
    for list in list_cmd:
        run_git(list, folder)

#print(run_git(["--version"], ".")) SUCCESS
print(init_folder("."))

