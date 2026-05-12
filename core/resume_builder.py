from __future__ import annotations

import logging
import re
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)


class ResumeBuilder:
    def __init__(self, template_path: str | Path = "resume_template.tex"):
        self.template_path = Path(template_path)

    def load_template(self) -> str:
        if not self.template_path.exists():
            raise FileNotFoundError(f"Template not found: {self.template_path}")
        return self.template_path.read_text(encoding="utf-8")

    def extract_section(self, latex: str, section_name: str) -> Optional[str]:
        """Извлекает содержимое секции из LaTeX-шаблона."""
        pattern = re.compile(
            rf"\\section\{{{re.escape(section_name)}\}}(.*?)(?=\\section\\|\\end{{document}})",
            re.DOTALL,
        )
        match = pattern.search(latex)
        return match.group(1).strip() if match else None

    def build_header(self, name: str, phone: str, email: str, telegram: str) -> str:
        return (
            "\\begin{center}\n"
            f"    \\textbf{{\\Huge \\scshape {name}}} \\\\ \\vspace{{1pt}}\n"
            f"    \\small {phone} $|$ \\href{{mailto:{email}}}{{\\underline{{{email}}}}} $|$\n"
            f"    \\href{{{telegram}}}{{\\underline{{{telegram}}}}}\n"
            "\\end{center}"
        )

    def build_skills_section(self, categories: dict[str, list[str]]) -> str:
        items = []
        for category, skills in categories.items():
            skills_str = ", ".join(skills)
            items.append(f"     \\textbf{{{category}}}{{: {skills_str} }} \\\\")
        items_str = "\n".join(items)
        return (
            "\\section{Технические навыки}\n"
            " \\begin{itemize}[leftmargin=0.15in, label={}]\n"
            "    \\small{\\item{\n"
            f"{items_str}\n"
            "    }}\n"
            " \\end{itemize}"
        )

    def build_experience_section(self, entries: list[dict]) -> str:
        parts = ["\\resumeSubHeadingListStart"]
        for entry in entries:
            parts.append(
                "    \\resumeSubheading\n"
                f"      {{{entry['title']}}}{{{entry['date']}}}\n"
                f"      {{{entry['subtitle']}}}{{{entry['location']}}}"
            )
            parts.append("      \\resumeItemListStart")
            for item in entry.get("items", []):
                parts.append(f"        \\resumeItem{{{item}}}")
            parts.append("      \\resumeItemListEnd")
        parts.append("  \\resumeSubHeadingListEnd")
        return "\n\n".join(parts)

    def save_resume(self, latex_content: str, output_path: str | Path) -> Path:
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(latex_content, encoding="utf-8")
        logger.info("Resume saved to %s", output_path)
        return output_path

    def replace_section(self, latex: str, section_name: str, new_content: str) -> str:
        """Заменяет содержимое секции в шаблоне."""
        pattern = re.compile(
            rf"(\\section\{{{re.escape(section_name)}\}})(.*?)(?=\\section{{|\\end{{document}})",
            re.DOTALL,
        )
        replacement = rf"\1\n{new_content}"
        if pattern.search(latex):
            return pattern.sub(replacement, latex)
        else:
            logger.warning("Section '%s' not found in template, appending before end", section_name)
            return latex.replace("\\end{document}", f"{new_content}\n\n\\end{{document}}")

    def replace_header(self, latex: str, new_header: str) -> str:
        pattern = re.compile(
            r"\\begin{center}.*?\\end{center}",
            re.DOTALL,
        )
        if pattern.search(latex):
            return pattern.sub(new_header, latex)
        return latex
