# Python BeautifulSoup Web Scraper

A robust, interactive command-line web scraper powered by Python, `BeautifulSoup4`, and `rich` for visually pleasing terminal output.

## Installation

1. Make sure Python 3.8+ is installed.
2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

## Usage

### 1. Terminal GUI / TUI Dashboard (Recommended)
Launch a full interactive dashboard directly in your terminal featuring form fields and scrolling log windows:
```bash
python scraper.py --tui
```

### 2. Interactive Wizard Mode
Alternatively, run without arguments to use a wizard:
```bash
python scraper.py
```

### 3. Perform a General Page Audit/Summary
Use the `--summary` flag to retrieve the page title, description, headers (H1, H2, H3), and link/image statistics:
```bash
python scraper.py https://quotes.toscrape.com/ --summary
```

### 4. Extract Specific Elements Using CSS Selectors
Target elements by class, ID, tag, or attribute.
For example, to extract all quote texts on Quotes to Scrape:
```bash
python scraper.py https://quotes.toscrape.com/ --selector ".quote .text"
```

### 5. Extract Element Attributes
For example, to get all links on a page using CSS Selector:
```bash
python scraper.py https://quotes.toscrape.com/ --selector ".quote span a" --attribute href
```

### 6. Save to JSON, CSV, or Markdown
Export the results using the `-o` / `--output` flag and specify the format using `-f` / `--format` (`json`, `csv`, or `markdown`):
```bash
python scraper.py https://quotes.toscrape.com/ --selector ".quote .text" -o output/quotes.json -f json
```

## Options Reference
```
positional arguments:
  url                   The target URL to scrape

options:
  -h, --help            show this help message and exit
  -s SELECTOR, --selector SELECTOR
                        CSS Selector to extract specific elements (e.g. '.class', 'h1')
  -a ATTRIBUTE, --attribute ATTRIBUTE
                        Extract specific HTML attribute instead of text (e.g. 'href' for links)
  -o OUTPUT, --output OUTPUT
                        Filepath to save results
  -f {json,csv,markdown}, --format {json,csv,markdown}
                        Output format (default: json)
  --summary             Perform a general page summary audit instead of selector scrape
  --user-agent USER_AGENT
                        Custom User-Agent header
```
