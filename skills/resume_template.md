# Jake's Resume LaTeX Template

Этот файл содержит описание шаблона Jake's Resume для агента.

## Структура документа

### Преамбула
```latex
\documentclass[letterpaper,11pt]{article}

\usepackage{latexsym}
\usepackage[empty]{fullpage}
\usepackage{titlesec}
\usepackage{marvosym}
\usepackage[usenames,dvipsnames]{color}
\usepackage{verbatim}
\usepackage{enumitem}
\usepackage[hidelinks]{hyperref}
\usepackage{fancyhdr}
\usepackage[russian,english]{babel}
\usepackage[utf8]{inputenc}
\usepackage[T2A]{fontenc}
\usepackage{tabularx}
\input{glyphtounicode}
```

### Стиль страницы
```latex
\pagestyle{fancy}
\fancyhf{}
\fancyfoot{}
\renewcommand{\headrulewidth}{0pt}
\renewcommand{\footrulewidth}{0pt}

\addtolength{\oddsidemargin}{-0.5in}
\addtolength{\evensidemargin}{-0.5in}
\addtolength{\textwidth}{1in}
\addtolength{\topmargin}{-.5in}
\addtolength{\textheight}{1.0in}

\urlstyle{same}
\raggedbottom
\raggedright
\setlength{\tabcolsep}{0in}

\titleformat{\section}{
  \vspace{-4pt}\scshape\raggedright\large
}{}{0em}{}[\color{black}\titlerule \vspace{-5pt}]

\pdfgentounicode=1
```

### Кастомные команды
- `\resumeItem{text}` — один пункт достижения
- `\resumeSubheading{Title}{Date}{Subtitle}{Location}` — заголовок места работы/образования
- `\resumeSubItem{text}` — подпункт (использует resumeItem)
- `\resumeSubHeadingListStart` / `\resumeSubHeadingListEnd` — список мест работы
- `\resumeItemListStart` / `\resumeItemListEnd` — список достижений

### Секции
1. **Header** — имя и контакты по центру
2. **О себе** — краткое описание
3. **Технические навыки** — grouped by category
4. **Опыт работы** — места с достижениями
5. **Курсы** — (опционально)
6. **Образование** — (опционально)
