import argparse
import csv
import json
import os
import sys
import time
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup
from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich.table import Table
from rich.prompt import Prompt, Confirm

console = Console()
error_console = Console(stderr=True)

DEFAULT_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
}

def fetch_page(url, headers=None, timeout=10, retries=3):
    """Fetches the page content with retry logic and returns a Response object."""
    if headers is None:
        headers = DEFAULT_HEADERS

    for attempt in range(retries):
        try:
            response = requests.get(url, headers=headers, timeout=timeout)
            response.raise_for_status()
            return response
        except requests.exceptions.RequestException as e:
            if attempt == retries - 1:
                raise e
            time.sleep(2 ** attempt)  # Exponential backoff
    return None

def extract_summary(soup, base_url):
    """Extracts page title, meta description, headers, and standard counts."""
    # Title
    title = soup.title.string.strip() if soup.title else "N/A"
    
    # Meta description
    meta_desc = "N/A"
    desc_tag = soup.find("meta", attrs={"name": "description"}) or soup.find("meta", attrs={"property": "og:description"})
    if desc_tag and desc_tag.get("content"):
        meta_desc = desc_tag.get("content").strip()

    # Headers
    headers = {
        "h1": [h.get_text().strip() for h in soup.find_all("h1")],
        "h2": [h.get_text().strip() for h in soup.find_all("h2")][:10], # Limit preview
        "h3": [h.get_text().strip() for h in soup.find_all("h3")][:10]  # Limit preview
    }

    # Links
    links = []
    for a in soup.find_all("a", href=True):
        href = a["href"]
        full_url = urljoin(base_url, href)
        text = a.get_text().strip() or "[No Text]"
        links.append({"text": text, "url": full_url})

    # Images
    images = []
    for img in soup.find_all("img", src=True):
        src = img["src"]
        full_src = urljoin(base_url, src)
        alt = img.get("alt", "").strip() or "[No Alt Text]"
        images.append({"alt": alt, "src": full_src})

    return {
        "title": title,
        "description": meta_desc,
        "headers": headers,
        "links_count": len(links),
        "links": links[:30],  # Sample list
        "images_count": len(images),
        "images": images[:30]  # Sample list
    }

def extract_by_selector_or_keyword(soup, selector=None, keyword=None, attr=None):
    """Extracts elements matching a CSS selector and/or containing a keyword."""
    import re
    if selector:
        elements = soup.select(selector)
    else:
        elements = soup.find_all(True)

    results = []
    seen = set()
    index = 1
    pattern = re.compile(re.escape(keyword), re.IGNORECASE) if keyword else None

    for el in elements:
        # Check if the element contains the keyword (in its direct text or sub-text)
        if pattern:
            if not el.string and not any(node for node in el.find_all(string=pattern)):
                continue
            if el.string and not pattern.search(el.string):
                continue
                
        # Skip top level structures if doing general keyword search
        if not selector and el.name in ['html', 'body', 'table', 'tbody', 'thead', 'tr', 'div'] and len(el.get_text().strip()) > 300:
            continue
            
        content = el.get_text().strip()
        # Skip empty results
        if not content and not attr:
            continue
            
        # Avoid duplicate matches
        if content in seen:
            continue
        seen.add(content)

        if attr:
            val = el.get(attr)
            content = val.strip() if val else ""
        
        results.append({
            "index": index,
            "tag": el.name,
            "content": content
        })
        index += 1
        
    return results

def save_output(data, filepath, fmt="json"):
    """Saves output data to JSON, CSV, or Markdown."""
    if not filepath:
        return

    os.makedirs(os.path.dirname(os.path.abspath(filepath)) or ".", exist_ok=True)

    if fmt == "json":
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=4, ensure_ascii=False)
    elif fmt == "csv":
        with open(filepath, "w", newline="", encoding="utf-8") as f:
            if isinstance(data, list) and len(data) > 0:
                writer = csv.DictWriter(f, fieldnames=data[0].keys())
                writer.writeheader()
                writer.writerows(data)
            elif isinstance(data, dict):
                # Flatten summary data for CSV
                writer = csv.writer(f)
                for key, val in data.items():
                    if isinstance(val, list):
                        writer.writerow([key, f"{len(val)} items"])
                    else:
                        writer.writerow([key, val])
    elif fmt == "markdown":
        with open(filepath, "w", encoding="utf-8") as f:
            if isinstance(data, dict):
                f.write(f"# {data.get('title', 'Scraped Page Summary')}\n\n")
                f.write(f"**URL/Description**: {data.get('description', '')}\n\n")
                f.write(f"### Headers\n")
                for h_type, h_list in data.get("headers", {}).items():
                    f.write(f"#### {h_type.upper()} Tags\n")
                    for h in h_list:
                        f.write(f"- {h}\n")
                f.write(f"\n### Links ({data.get('links_count')} total)\n")
                for link in data.get("links", []):
                    f.write(f"- [{link['text']}]({link['url']})\n")
            elif isinstance(data, list):
                f.write("# Selector Scrape Results\n\n")
                for item in data:
                    f.write(f"### Element {item['index']} ({item['tag']})\n")
                    f.write(f"{item['content']}\n\n")

def run_interactive_wizard():
    """Interactive wizard to guide the user through scraping options."""
    console.print("\n[bold yellow]Interactive Scraper Wizard[/bold yellow]")
    console.print("Let's configure your scraping task step-by-step.\n")
    
    url = Prompt.ask("[bold cyan]1. Enter the Target URL to Scrape[/bold cyan]")
    while not url.startswith("http://") and not url.startswith("https://"):
        console.print("[bold red]Invalid URL! Must start with http:// or https://[/bold red]")
        url = Prompt.ask("[bold cyan]Enter the Target URL to Scrape[/bold cyan]")
        
    scrape_type = Prompt.ask(
        "[bold cyan]2. What would you like to scrape?[/bold cyan]",
        choices=["summary", "selector"],
        default="summary"
    )
    
    summary = False
    selector = None
    attribute = None
    
    if scrape_type == "summary":
        summary = True
    else:
        selector = Prompt.ask("[bold cyan]Enter the CSS Selector[/bold cyan] (e.g. '.quote', 'a', 'h1')")
        use_attr = Confirm.ask("[bold cyan]Do you want to extract a specific HTML attribute (e.g. href, src)?[/bold cyan]", default=False)
        if use_attr:
            attribute = Prompt.ask("[bold cyan]Enter the attribute name[/bold cyan]")

    save_to_file = Confirm.ask("[bold cyan]3. Would you like to save the output to a file?[/bold cyan]", default=False)
    output = None
    fmt = "json"
    if save_to_file:
        output = Prompt.ask("[bold cyan]Enter the output filepath[/bold cyan]", default="scraped_data.json")
        fmt = Prompt.ask(
            "[bold cyan]Choose the output format[/bold cyan]",
            choices=["json", "csv", "markdown"],
            default="json"
        )
        
    class InteractiveArgs:
        def __init__(self):
            self.url = url
            self.selector = selector
            self.attribute = attribute
            self.output = output
            self.format = fmt
            self.summary = summary
            self.user_agent = None

    return InteractiveArgs()

def main():
    # If no arguments, launch TUI
    if len(sys.argv) == 1:
        from tui import ScraperTUI
        app = ScraperTUI()
        app.run()
        sys.exit(0)
    else:
        parser = argparse.ArgumentParser(description="BeautifulSoup Terminal Web Scraper")
        parser.add_argument("url", nargs="?", help="The target URL to scrape")
        parser.add_argument("-s", "--selector", help="CSS Selector to extract specific elements (e.g. '.class', 'h1')")
        parser.add_argument("-k", "--keyword", help="Search and extract elements containing this keyword (case-insensitive)")
        parser.add_argument("-a", "--attribute", help="Extract specific HTML attribute instead of text (e.g. 'href' for links)")
        parser.add_argument("-o", "--output", help="Filepath to save results")
        parser.add_argument("-f", "--format", choices=["json", "csv", "markdown"], default="json", help="Output format (default: json)")
        parser.add_argument("--summary", action="store_true", help="Perform a general page summary audit instead of selector scrape")
        parser.add_argument("--user-agent", help="Custom User-Agent header")
        parser.add_argument("-t", "--tui", action="store_true", help="Launch the terminal-based interactive GUI dashboard")

        args = parser.parse_args()

        if args.tui or not args.url:
            from tui import ScraperTUI
            app = ScraperTUI()
            app.run()
            sys.exit(0)

        # Create visual headers in console
        console.print("[bold blue]=======================================[/bold blue]")
        console.print("[bold white]   BeautifulSoup Python Web Scraper[/bold white]")
        console.print("[bold blue]=======================================[/bold blue]")
        console.print(f"[cyan]Target URL:[/cyan] {args.url}")

    headers = DEFAULT_HEADERS.copy()
    if args.user_agent:
        headers["User-Agent"] = args.user_agent

    try:
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            transient=True
        ) as progress:
            progress.add_task(description="Fetching page content...", total=None)
            response = fetch_page(args.url, headers=headers)
            soup = BeautifulSoup(response.text, "lxml" if "lxml" in sys.modules else "html.parser")

        console.print("[bold green][+][/bold green] Page fetched and parsed successfully!\n")

        if args.summary or (not args.selector and not args.keyword):
            console.print("[bold yellow]Performing general page summary audit...[/bold yellow]")
            results = extract_summary(soup, args.url)
            
            # Print Summary Table
            table = Table(title="Page Meta Summary", show_header=True, header_style="bold magenta")
            table.add_column("Property", style="dim", width=20)
            table.add_column("Value")
            table.add_row("Title", results["title"])
            table.add_row("Description", results["description"])
            table.add_row("H1 Count", str(len(results["headers"]["h1"])))
            table.add_row("Total Links", str(results["links_count"]))
            table.add_row("Total Images", str(results["images_count"]))
            console.print(table)
            
            # H1 display
            if results["headers"]["h1"]:
                console.print("\n[bold cyan]H1 Headers found:[/bold cyan]")
                for h in results["headers"]["h1"]:
                    console.print(f" - {h}")

        else:
            if args.selector and args.keyword:
                console.print(f"[bold yellow]Extracting elements matching CSS selector:[/bold yellow] `{args.selector}` and containing keyword: `{args.keyword}`")
            elif args.selector:
                console.print(f"[bold yellow]Extracting elements matching CSS selector:[/bold yellow] `{args.selector}`")
            else:
                console.print(f"[bold yellow]Extracting elements containing keyword:[/bold yellow] `{args.keyword}`")
                
            results = extract_by_selector_or_keyword(soup, args.selector, args.keyword, args.attribute)
            
            if not results:
                console.print("[bold red]No matching elements found![/bold red]")
                return

            console.print(f"[bold green][+][/bold green] Found {len(results)} matches.")

            # Preview Table
            table = Table(title="Extracted Elements (Top 10 Preview)", show_header=True, header_style="bold magenta")
            table.add_column("Index", justify="right", style="dim", width=6)
            table.add_column("Tag", style="cyan", width=10)
            table.add_column("Content Preview", overflow="ellipsis")
            
            for item in results[:10]:
                preview = item["content"].replace("\n", " ")
                if len(preview) > 80:
                    preview = preview[:77] + "..."
                table.add_row(str(item["index"]), item["tag"], preview)
            console.print(table)

        if args.output:
            save_output(results, args.output, args.format)
            console.print(f"\n[bold green][+][/bold green] Saved output to [underline]{args.output}[/underline] ({args.format.upper()})")

    except Exception as e:
        error_console.print(f"\n[bold red]Error occurred:[/bold red] {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()
