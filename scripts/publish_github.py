import argparse
import html
import json
import shutil
import subprocess
import sys
from pathlib import Path

FALLBACK_GH = Path(r"C:\Users\admin\.gemini\antigravity\scratch\gh-cli\bin\gh.exe")


def find_gh() -> str:
    found = shutil.which("gh")
    if found:
        return found
    if FALLBACK_GH.exists():
        return str(FALLBACK_GH)
    raise FileNotFoundError("Could not locate GitHub CLI (gh) on PATH or in scratch/gh-cli/bin/gh.exe")


def generate_watch_page(project_dir: Path, cfg: dict, owner: str, repo: str, out_name: str):
    title = html.escape(cfg.get("title", "Illustrated 3D Animation"))
    subtitle = html.escape(cfg.get("subtitle", "1-Minute Illustrated 3D Cinematic Animation"))
    kicker = html.escape(cfg.get("kicker", "Illustrated 3D Feature"))
    speaker = html.escape(cfg.get("speaker", ""))
    org = html.escape(cfg.get("organization", ""))
    subcredit = html.escape(cfg.get("subcredit", ""))
    yt_url = html.escape(cfg.get("youtube_url", ""))
    citations = html.escape(" · ".join(cfg.get("key_citations", [])))

    speaker_line = f"Message by <strong>{speaker}</strong>" + (f" &middot; {org}" if org else "") if speaker else org
    yt_btn = f'<a class="btn btn-outline" href="{yt_url}" target="_blank" rel="noopener">Watch Original on YouTube</a>' if yt_url else ""

    page = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{title}</title>
  <style>
    :root {{ --bg:#080d1a; --card:#0f172a; --gold:#e8b654; --gold-soft:rgba(232,182,84,.28); --ivory:#fffaf0; --muted:#b8c4db; }}
    * {{ box-sizing:border-box; margin:0; padding:0; }}
    body {{ min-height:100vh; background:radial-gradient(circle at 50% 0%,#172546 0%,var(--bg) 62%); color:var(--ivory); font-family:"Segoe UI",system-ui,sans-serif; display:flex; flex-direction:column; align-items:center; padding:36px 20px 56px; }}
    .wrap {{ width:100%; max-width:1080px; }}
    .kicker {{ color:var(--gold); font-size:13px; font-weight:700; letter-spacing:.22em; text-transform:uppercase; margin-bottom:10px; }}
    h1 {{ font-family:Georgia,serif; font-size:clamp(28px,4vw,46px); margin-bottom:8px; }}
    .subtitle {{ font-family:Georgia,serif; font-style:italic; color:#f4d286; font-size:clamp(16px,2vw,22px); margin-bottom:22px; }}
    .player-shell {{ background:var(--card); border:1px solid var(--gold-soft); border-radius:18px; overflow:hidden; box-shadow:0 24px 64px rgba(0,0,0,.58); }}
    video {{ display:block; width:100%; aspect-ratio:16/9; background:#050811; }}
    .meta-bar {{ display:flex; flex-wrap:wrap; gap:14px; align-items:center; justify-content:space-between; padding:18px 24px; border-top:1px solid var(--gold-soft); background:rgba(8,13,26,.7); }}
    .speaker {{ font-size:15px; }}
    .speaker strong {{ color:var(--gold); }}
    .speaker span {{ display:block; margin-top:4px; font-size:13px; color:var(--muted); }}
    .actions {{ display:flex; flex-wrap:wrap; gap:10px; }}
    .btn {{ display:inline-flex; align-items:center; padding:10px 18px; border-radius:10px; text-decoration:none; font-size:14px; font-weight:600; }}
    .btn-primary {{ background:linear-gradient(135deg,#f2c86b,#d49b35); color:#0b1120; }}
    .btn-outline {{ border:1px solid var(--gold-soft); color:var(--ivory); background:rgba(255,255,255,.04); }}
    footer {{ margin-top:24px; text-align:center; font-size:13px; color:var(--muted); line-height:1.6; }}
  </style>
</head>
<body>
  <main class="wrap">
    <div class="kicker">{kicker}</div>
    <h1>{title}</h1>
    <p class="subtitle">{subtitle}</p>
    <div class="player-shell">
      <video controls playsinline preload="metadata" poster="assets/scene_01.jpg">
        <source src="renders/{html.escape(out_name)}" type="video/mp4" />
      </video>
      <div class="meta-bar">
        <div class="speaker">
          {speaker_line}
          <span>{subcredit}</span>
        </div>
        <div class="actions">
          <a class="btn btn-primary" href="renders/{html.escape(out_name)}" download>Download 1080p MP4</a>
          {yt_btn}
        </div>
      </div>
    </div>
    <footer>{citations}</footer>
  </main>
</body>
</html>
"""
    (project_dir / "index.html").write_text(page, encoding="utf-8")

    readme = f"""# {cfg.get('title', repo)}

- **Watch Online (GitHub Pages):** https://{owner}.github.io/{repo}/
- **Direct 1080p MP4:** `renders/{out_name}`
- **Source YouTube Video:** {cfg.get('youtube_url', '')}
- **Speaker / Attribution:** {cfg.get('speaker', '')} {('· ' + cfg.get('organization', '')) if cfg.get('organization') else ''}
"""
    (project_dir / "README.md").write_text(readme, encoding="utf-8")
    (project_dir / ".gitignore").write_text("work/\naudio/*.wav\naudio/*.mp3\n__pycache__/\n*.pyc\n", encoding="utf-8")


def prepare_repo(project_dir: Path, cfg: dict, owner: str, repo: str, out_name: str):
    generate_watch_page(project_dir, cfg, owner, repo, out_name)
    if not (project_dir / ".git").exists():
        subprocess.run(["git", "-C", str(project_dir), "init", "-b", "main"], check=True)
    subprocess.run(
        ["git", "-C", str(project_dir), "add", ".gitignore", "README.md", "index.html", "project.json", "assets/", f"renders/{out_name}"],
        check=True,
    )
    status = subprocess.check_output(["git", "-C", str(project_dir), "status", "--porcelain"], text=True).strip()
    if status:
        subprocess.run(["git", "-C", str(project_dir), "commit", "-m", f"Publish Illustrated 3D animation: {cfg.get('title', repo)}"], check=True)
    print(f"Prepared local Git repository for {owner}/{repo}")


def push_and_publish(project_dir: Path, cfg: dict, owner: str, repo: str, out_name: str, tag: str):
    gh = find_gh()
    full_repo = f"{owner}/{repo}"
    check = subprocess.run([gh, "repo", "view", full_repo], capture_output=True, text=True)
    if check.returncode != 0:
        subprocess.run(
            [
                gh, "repo", "create", full_repo, "--public",
                "--source", str(project_dir), "--remote", "origin", "--push",
                "--description", f"Illustrated 3D animation: {cfg.get('title', repo)}",
            ],
            check=True,
        )
    else:
        remotes = subprocess.check_output(["git", "-C", str(project_dir), "remote"], text=True)
        if "origin" not in remotes.splitlines():
            subprocess.run(["git", "-C", str(project_dir), "remote", "add", "origin", f"https://github.com/{full_repo}.git"], check=True)
        subprocess.run(["git", "-C", str(project_dir), "push", "-u", "origin", "main"], check=True)

    # Enable GitHub Pages (idempotent)
    subprocess.run(
        [gh, "api", "-X", "POST", f"repos/{full_repo}/pages", "-f", "source[branch]=main", "-f", "source[path]=/"],
        capture_output=True,
        text=True,
    )

    # Create or update Release with direct MP4 asset
    mp4 = project_dir / "renders" / out_name
    rel_check = subprocess.run([gh, "release", "view", tag, "--repo", full_repo], capture_output=True, text=True)
    if rel_check.returncode == 0:
        subprocess.run([gh, "release", "upload", tag, str(mp4), "--repo", full_repo, "--clobber"], check=True)
    else:
        subprocess.run(
            [
                gh, "release", "create", tag, str(mp4),
                "--repo", full_repo,
                "--title", f"{cfg.get('title', repo)} ({tag})",
                "--notes", f"1-minute Illustrated 3D animation based on {cfg.get('youtube_url', '')}",
            ],
            check=True,
        )

    print("\n=== SHAREABLE LINKS ===")
    print(f"Watch Page (GitHub Pages): https://{owner}.github.io/{repo}/")
    print(f"Direct MP4 Download (CDN): https://github.com/{full_repo}/releases/download/{tag}/{out_name}")
    print(f"GitHub Release:            https://github.com/{full_repo}/releases/tag/{tag}")
    print(f"GitHub Repository:         https://github.com/{full_repo}")


def main():
    parser = argparse.ArgumentParser(description="Prepare and publish Illustrated 3D video to GitHub Pages + Release.")
    parser.add_argument("project_dir", help="Project folder containing project.json and renders/")
    parser.add_argument("--owner", help="GitHub username (defaults to git global user.name)")
    parser.add_argument("--repo", help="GitHub repo slug (defaults to project.json slug or folder name)")
    parser.add_argument("--tag", default="v1.0", help="Release tag (default: v1.0)")
    parser.add_argument("--prepare", action="store_true", help="Only write index.html/README/.gitignore and commit locally")
    parser.add_argument("--push", action="store_true", help="Push to GitHub, enable Pages, and upload Release")
    args = parser.parse_args()

    pdir = Path(args.project_dir)
    cfg = json.loads((pdir / "project.json").read_text(encoding="utf-8"))
    owner = args.owner or subprocess.check_output(["git", "config", "--global", "user.name"], text=True).strip()
    repo = args.repo or cfg.get("slug") or pdir.name
    out_name = cfg.get("output_name") or f"{cfg.get('slug', pdir.name)}-v1.mp4"

    if args.prepare:
        prepare_repo(pdir, cfg, owner, repo, out_name)
    elif args.push:
        push_and_publish(pdir, cfg, owner, repo, out_name, args.tag)
    else:
        prepare_repo(pdir, cfg, owner, repo, out_name)
        push_and_publish(pdir, cfg, owner, repo, out_name, args.tag)


if __name__ == "__main__":
    main()
