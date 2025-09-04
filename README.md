# Getting Started

To start, simply run 

```
docker compose up --build -d
```

Open Docker Desktop to look at the individual containers and click on their links to access their services.

Credentials to each services are in the docker-compose.yml file.

# Troubleshooting

1) Start Docker Desktop + Linux engine

Open Docker Desktop from Start menu.

Wait until it shows Engine running (green).

In the tray icon menu, ensure you’re on Linux containers (if you see “Switch to Windows containers…”, you’re already on Linux; if you see “Switch to Linux containers…”, click it).

2) Make sure WSL2 is enabled (Docker’s Linux backend)

Run PowerShell as Administrator:

```
## Enable required Windows features (safe to re-run)

dism.exe /online /enable-feature /featurename:VirtualMachinePlatform /all /norestart
dism.exe /online /enable-feature /featurename:Microsoft-Windows-Subsystem-Linux /all /norestart


## Set WSL2 as default

wsl --set-default-version 2
```

Reboot if Windows asks.

Then check that Docker’s internal WSL distros exist:
```
wsl -l -v
```

You should see docker-desktop and docker-desktop-data listed and on Version 2.

If they’re missing:

Launch Docker Desktop again (it will create them), or

Run wsl --install (will install a default Ubuntu; still fine for Docker).

3) Ensure the Docker service is actually running

```
Get-Service com.docker.service
# If not Running:
Start-Service com.docker.service
```

4) Sanity checks

```
docker version          # both Client and Server sections should show up
docker context ls       # ensure you're on the 'default' context
docker run hello-world  # test pulling/running a Linux image
```

5) Run your stack

From the project folder (where docker-compose.yml lives):

```
docker compose up --build -d
```
