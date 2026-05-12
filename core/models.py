from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Optional


class InterfaceType(str, Enum):
    CLI = "cli"
    TELEGRAM = "telegram"
    TUI = "tui"


@dataclass
class ContactInfo:
    name: str
    phone: str
    email: str
    telegram: str


@dataclass
class JobRequirement:
    category: str
    skills: list[str]
    importance: str  # must / should / nice


@dataclass
class VacancyInfo:
    title: str
    company: Optional[str] = None
    description: str = ""
    requirements: list[JobRequirement] = field(default_factory=list)
    responsibilities: list[str] = field(default_factory=list)
    source_url: Optional[str] = None


@dataclass
class ExperienceFact:
    content: str
    category: str  # skills / work_experience / education / courses
    relevance_score: float = 0.0
    source: str = ""


@dataclass
class ResumeSection:
    name: str
    latex_content: str
    order: int = 0


@dataclass
class GeneratedResume:
    filepath: str
    latex_content: str
    sections: list[ResumeSection] = field(default_factory=list)
    compiled: bool = False
    pdf_path: Optional[str] = None


@dataclass
class AgentContext:
    vacancy: VacancyInfo
    relevant_facts: list[ExperienceFact] = field(default_factory=list)
    gaps: list[str] = field(default_factory=list)
    user_answers: dict[str, str] = field(default_factory=dict)
    resume: Optional[GeneratedResume] = None
