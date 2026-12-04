import subprocess

command = ["ls", "-l"]

run = subprocess.run(command, capture_output=True, text=True)

if run.returncode == 0:
    print(run.stdout)
else:
    print(run.stderr)