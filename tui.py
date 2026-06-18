import sys
import re
from bs4 import BeautifulSoup
from urllib.parse import urljoin

from textual.app import App, ComposeResult
from textual.containers import Container, Horizontal, Vertical
from textual.widgets import Header, Footer, Input, Button, Label, RichLog

# Import our helper scraper functions
from scraper import fetch_page, extract_summary, extract_by_selector_or_keyword

def is_css_selector(query: str) -> bool:
    """Detects if a search query is a CSS selector or a raw text keyword."""
    if not query:
        return False
    query = query.strip()
    if query.startswith(('.', '#', '*', '[', ':')):
        return True
    
    # Common HTML tags
    common_tags = {
        'html', 'body', 'div', 'span', 'p', 'a', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6', 
        'img', 'table', 'tr', 'td', 'th', 'ul', 'ol', 'li', 'form', 'input', 'button', 
        'header', 'footer', 'section', 'article', 'aside', 'main'
    }
    if query.lower() in common_tags:
        return True
        
    # Check if it has simple space-separated tag structures (e.g. "div a") without text punctuation
    if re.search(r'[\s>+~]', query) and not re.search(r'[^a-zA-Z0-9\s\.\#\*\>\+\~\[\]\:\=\'\"]', query):
        return True
        
    return False

class ScraperTUI(App):
    CSS = """
    Screen {
        background: #1e1e2e;
    }
    
    #title-label {
        text-style: bold;
        color: #89b4fa;
        text-align: center;
        margin: 1 0;
    }

    .form-container {
        width: 40%;
        background: #252538;
        border: tall #89b4fa;
        padding: 1;
        margin-right: 1;
    }

    .output-container {
        width: 60%;
        background: #181825;
        border: tall #a6e3a1;
        padding: 1;
    }

    Label {
        color: #cdd6f4;
        margin-top: 1;
        text-style: bold;
    }

    Input {
        background: #313244;
        color: #cdd6f4;
        border: none;
        margin-bottom: 1;
    }

    Input:focus {
        border: double #89b4fa;
    }

    Button {
        width: 100%;
        background: #a6e3a1;
        color: #11111b;
        margin-top: 2;
        text-style: bold;
        border: none;
    }

    Button:hover {
        background: #94e2d5;
    }
    """

    def compose(self) -> ComposeResult:
        yield Header()
        yield Label("BeautifulSoup Simple Web Scraper", id="title-label")
        yield Horizontal(
            Vertical(
                Label("1. URL or Pasted HTML:"),
                Input(placeholder="e.g. https://quotes.toscrape.com/ or paste HTML", id="source-input"),

                Label("2. Search / Select (Selector or Keyword):"),
                Input(placeholder="e.g. .quote, h1, or 'gold price'", id="query-input"),

                Button("Scrape & Extract", id="scrape-btn"),
                id="form"
            , classes="form-container"),
            Vertical(
                Label("Results:"),
                RichLog(id="results-log", highlight=True, markup=True),
                id="output"
            , classes="output-container")
        )
        yield Footer()

    def on_mount(self) -> None:
        self.log_widget = self.query_one("#results-log", RichLog)
        self.log_widget.write("[bold cyan]Scraper Ready.[/bold cyan] Enter a URL or HTML and a search term, then click 'Scrape & Extract'.")

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "scrape-btn":
            self.run_scraping()

    def run_scraping(self) -> None:
        source = self.query_one("#source-input", Input).value.strip()
        query = self.query_one("#query-input", Input).value.strip()

        self.log_widget.clear()

        if not source:
            self.log_widget.write("[bold red]Error: URL or pasted HTML content is required![/bold red]")
            return

        is_url = source.startswith("http://") or source.startswith("https://")
        
        try:
            if is_url:
                self.log_widget.write(f"[yellow]Fetching URL:[/yellow] {source}...")
                response = fetch_page(source)
                html_content = response.text
                self.log_widget.write("[bold green]✔ Loaded successfully.[/bold green]\n")
            else:
                self.log_widget.write("[yellow]Using raw HTML content...[/yellow]")
                html_content = source

            soup = BeautifulSoup(html_content, "lxml" if "lxml" in sys.modules else "html.parser")

            if not query:
                # Default: perform a page summary
                self.log_widget.write("[bold magenta]--- Page Summary ---[/bold magenta]")
                summary = extract_summary(soup, source if is_url else "Pasted HTML")
                self.log_widget.write(f"[cyan]Title:[/cyan] {summary['title']}")
                self.log_widget.write(f"[cyan]Description:[/cyan] {summary['description']}")
                self.log_widget.write(f"[cyan]Total Links:[/cyan] {summary['links_count']}")
                self.log_widget.write(f"[cyan]Total Images:[/cyan] {summary['images_count']}\n")
                if summary['headers']['h1']:
                    self.log_widget.write("[bold cyan]H1 Headers:[/bold cyan]")
                    for h1 in summary['headers']['h1']:
                        self.log_widget.write(f" - {h1}")
            else:
                # Auto detect if query is CSS selector or Keyword search
                is_selector = is_css_selector(query)
                
                if is_selector:
                    self.log_widget.write(f"[yellow]Running CSS Selector search for:[/yellow] `{query}`")
                    results = extract_by_selector_or_keyword(soup, selector=query)
                else:
                    self.log_widget.write(f"[yellow]Running Keyword Search for:[/yellow] `{query}`")
                    results = extract_by_selector_or_keyword(soup, keyword=query)

                if not results:
                    self.log_widget.write("[bold red]No matching elements found![/bold red]")
                    return

                self.log_widget.write(f"[bold green]Found {len(results)} matches:[/bold green]\n")
                for item in results:
                    prefix = f"[cyan][{item['index']}][/cyan] [dim]<{item['tag']}>[/dim] "
                    content = item['content'].replace("\n", " ")
                    if len(content) > 120:
                        content = content[:117] + "..."
                    self.log_widget.write(f"{prefix}{content}")

        except Exception as e:
            self.log_widget.write(f"[bold red]Error occurred:[/bold red] {e}")

if __name__ == "__main__":
    app = ScraperTUI()
    app.run()
