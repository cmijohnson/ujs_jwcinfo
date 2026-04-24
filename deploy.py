"""Deploy any2rss to remote server via SSH."""

import os
import time
import paramiko
from pathlib import Path

HOST = "47.105.35.158"
USER = "root"
PASS = "WJcxc9072005@"
DEPLOY_DIR = "/opt/ujs_jwcinfo"
LOCAL_DIR = Path(__file__).parent
DOMAIN = "rss.cmiteam.top"

# Files to upload
UPLOAD_FILES = [
    "Dockerfile",
    "requirements.txt",
    "config.example.yaml",
    "config.yaml",
    "run.py",
]
UPLOAD_DIRS = [
    "any2rss",
    "static",
]


def run(ssh, cmd, timeout=300):
    print(f"  $ {cmd}")
    stdin, stdout, stderr = ssh.exec_command(cmd, timeout=timeout)
    out = stdout.read().decode()
    err = stderr.read().decode()
    if out.strip():
        print(f"    {out.strip()}")
    if err.strip():
        print(f"    [err] {err.strip()[:300]}")
    return out, err


def upload_dir(sftp, local_dir, remote_dir):
    """Recursively upload a directory."""
    for item in os.listdir(local_dir):
        local_path = os.path.join(local_dir, item)
        remote_path = f"{remote_dir}/{item}"
        if os.path.isdir(local_path):
            try:
                sftp.mkdir(remote_path)
            except IOError:
                pass
            upload_dir(sftp, local_path, remote_path)
        else:
            sftp.put(local_path, remote_path)


def deploy():
    print(f"Connecting to {HOST}...")
    ssh = paramiko.SSHClient()
    ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    ssh.connect(HOST, username=USER, password=PASS, timeout=15)
    sftp = ssh.open_sftp()
    print("Connected!\n")

    # 1. Install Docker if needed
    print("=== 1. Checking Docker ===")
    out, _ = run(ssh, "docker --version 2>/dev/null")
    if "Docker version" not in out:
        print("Installing Docker...")
        run(ssh, "curl -fsSL https://get.docker.com | sh", timeout=300)
        run(ssh, "systemctl enable docker && systemctl start docker")

    # 2. Create deploy dir and upload code
    print("\n=== 2. Uploading code ===")
    run(ssh, f"mkdir -p {DEPLOY_DIR}")
    for f in UPLOAD_FILES:
        local = str(LOCAL_DIR / f)
        remote = f"{DEPLOY_DIR}/{f}"
        print(f"  uploading {f}")
        sftp.put(local, remote)
    for d in UPLOAD_DIRS:
        remote_dir = f"{DEPLOY_DIR}/{d}"
        try:
            sftp.mkdir(remote_dir)
        except IOError:
            pass
        print(f"  uploading {d}/")
        upload_dir(sftp, str(LOCAL_DIR / d), remote_dir)

    # 3. Ensure config.yaml exists
    print("\n=== 3. Checking config ===")
    out, _ = run(ssh, f"test -f {DEPLOY_DIR}/config.yaml && echo OK")
    if "OK" not in out:
        run(ssh, f"cp {DEPLOY_DIR}/config.example.yaml {DEPLOY_DIR}/config.yaml")

    # 4. Update base_url in config
    print("\n=== 4. Updating config base_url ===")
    run(ssh, f"sed -i 's|base_url:.*|base_url: \"http://{DOMAIN}\"|' {DEPLOY_DIR}/config.yaml")

    # 5. Stop old container
    print("\n=== 5. Cleaning old container ===")
    run(ssh, "docker stop ujs-jwcinfo 2>/dev/null; docker rm ujs-jwcinfo 2>/dev/null")

    # 6. Build image
    print("\n=== 6. Building Docker image ===")
    run(ssh, f"cd {DEPLOY_DIR} && docker build -t ujs-jwcinfo .", timeout=600)

    # 7. Run container
    print("\n=== 7. Starting container ===")
    run(ssh, (
        "docker run -d "
        "--name ujs-jwcinfo "
        "--restart unless-stopped "
        "-p 8000:8000 "
        f"-v {DEPLOY_DIR}/state:/app/state "
        "ujs-jwcinfo"
    ))

    # 8. Verify
    print("\n=== 8. Verifying ===")
    time.sleep(5)
    out, _ = run(ssh, "docker ps --filter name=ujs-jwcinfo --format '{{.Status}}'")
    if "Up" in out:
        print(f"  Container is running: {out.strip()}")
    else:
        print("  Checking logs...")
        run(ssh, "docker logs ujs-jwcinfo --tail 30")

    # 9. Test
    out, _ = run(ssh, "curl -s -o /dev/null -w '%{http_code}' http://localhost:8000/")
    print(f"\n  HTTP check: {out.strip()}")

    sftp.close()
    ssh.close()

    print(f"""
========================================
  部署完成!
========================================
  服务器: http://{HOST}:8000
  域名:   http://{DOMAIN} (需配置 DNS 解析)

  DNS 配置:
    A 记录: rss → {HOST}

  常用命令:
    docker logs -f ujs-jwcinfo
    docker restart ujs-jwcinfo
========================================
""")


if __name__ == "__main__":
    deploy()
