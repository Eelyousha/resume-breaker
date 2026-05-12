from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path


def compile_latex(
    tex_path: str | Path,
    docker_image: str = "texlive/texlive:latest",
    output_dir: str | None = None,
) -> bool:
    tex_path = Path(tex_path).resolve()
    if not tex_path.exists():
        print(f"❌ File not found: {tex_path}")
        return False

    if output_dir is None:
        output_dir = str(tex_path.parent.resolve())
    else:
        output_dir = Path(output_dir).resolve()
        output_dir.mkdir(parents=True, exist_ok=True)

    print(f"📄 Compiling {tex_path.name}...")
    print(f"🐳 Using Docker image: {docker_image}")

    result = subprocess.run(
        [
            "docker", "run", "--rm",
            "-v", f"{output_dir}:/data",
            docker_image,
            "pdflatex", "-interaction=nonstopmode",
            f"/data/{tex_path.name}",
        ],
        capture_output=True,
        text=True,
        timeout=120,
    )

    if result.returncode != 0:
        print("❌ Compilation failed")
        print("📋 Last 50 lines of log:")
        print("\n".join(result.stdout.split("\n")[-50:]))
        return False

    pdf_path = tex_path.with_suffix(".pdf")
    print(f"✅ PDF generated: {pdf_path}")
    return True


def main():
    parser = argparse.ArgumentParser(description="Compile LaTeX resume via Docker")
    parser.add_argument("tex_path", help="Path to .tex file")
    parser.add_argument("--docker-image", default="texlive/texlive:latest", help="Docker image")
    parser.add_argument("--output-dir", default=None, help="Output directory")
    args = parser.parse_args()

    success = compile_latex(
        tex_path=args.tex_path,
        docker_image=args.docker_image,
        output_dir=args.output_dir,
    )
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()
