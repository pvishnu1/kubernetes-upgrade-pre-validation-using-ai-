#!/usr/bin/env python3
"""
k8s-upgrade-analyzer — Kubernetes Upgrade Feasibility & Risk Assessment CLI
Uses OpenAI GPT-4o to perform a comprehensive pre-upgrade review based on
kubectl output you supply.
"""

import os
import sys
import subprocess
import tempfile
from pathlib import Path
from datetime import datetime

import click
from dotenv import load_dotenv
from openai import OpenAI
from rich.console import Console
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, TextColumn, TimeElapsedColumn
from rich.syntax import Syntax
from rich.table import Table
from rich.text import Text
from rich import box

from prompt import SYSTEM_PROMPT, USER_PROMPT_TEMPLATE

# ── Load .env from the directory of this script ──────────────────────────────
load_dotenv(dotenv_path=Path(__file__).parent / ".env")

console = Console()

# ── Helpers ───────────────────────────────────────────────────────────────────

def get_openai_client() -> OpenAI:
    api_key = os.getenv("OPENAI_API_KEY", "")
    base_url = os.getenv(
        "OPENAI_BASE_URL",
        "https://llm.kimchi.dev/openai/v1"
    )

    if not api_key:
        console.print(
            Panel(
                "[bold red]OPENAI_API_KEY is not set.[/]\n\n"
                "Edit [cyan].env[/] in the tool directory and set a real key:\n"
                "  [green]OPENAI_API_KEY=castai_v...[/]",
                title="Configuration Error",
                border_style="red",
            )
        )
        sys.exit(1)

    return OpenAI(
        api_key=api_key,
        base_url=base_url,
        timeout=int(os.getenv("OPENAI_TIMEOUT", "120"))
    )

def collect_kubectl_output(commands: list[tuple[str, str]]) -> str:
    """Run a list of (label, cmd) pairs and return combined output."""
    parts = []
    for label, cmd in commands:
        console.print(f"  [dim]Running:[/] [cyan]{cmd}[/]")
        try:
            result = subprocess.run(
                cmd, shell=True, capture_output=True, text=True, timeout=30
            )
            stdout = result.stdout.strip()
            stderr = result.stderr.strip()
            output = stdout if stdout else f"(no output){(' — ' + stderr) if stderr else ''}"
        except subprocess.TimeoutExpired:
            output = "(timed out)"
        except Exception as exc:  # noqa: BLE001
            output = f"(error: {exc})"
        parts.append(f"### {label}\n```\n{output}\n```")
    return "\n\n".join(parts)


def parse_simple_version(v: str) -> tuple[int, int]:
    """Return (major, minor) from a version string like '1.27' or 'v1.27.3'."""
    v = v.lstrip("vV")
    parts = v.split(".")
    try:
        return int(parts[0]), int(parts[1])
    except (IndexError, ValueError):
        return 0, 0


def validate_upgrade_path(source: str, target: str) -> None:
    smaj, smin = parse_simple_version(source)
    tmaj, tmin = parse_simple_version(target)
    if (smaj, smin) == (0, 0) or (tmaj, tmin) == (0, 0):
        console.print("[yellow]Warning:[/] could not parse version strings — proceeding anyway.")
        return
    if (tmaj, tmin) <= (smaj, smin):
        console.print(
            Panel(
                f"[bold red]TARGET_VERSION ({target}) is not newer than SOURCE_VERSION ({source}).[/]\n"
                "Please provide a valid upgrade path.",
                title="Invalid Version Range",
                border_style="red",
            )
        )
        sys.exit(1)
    skew = (tmaj * 100 + tmin) - (smaj * 100 + smin)
    if skew > 2:
        console.print(
            Panel(
                f"[bold yellow]Upgrading {skew} minor versions at once ({source} → {target}).[/]\n"
                "Kubernetes supports only N→N+1 minor upgrades.\n"
                "The assessment will flag this, but consider a step-wise upgrade plan.",
                title="⚠  Large Version Skew",
                border_style="yellow",
            )
        )


def save_report(content: str, source: str, target: str, output_path: str | None) -> Path:
    if output_path:
        path = Path(output_path)
    else:
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        src = source.lstrip("vV").replace(".", "")
        tgt = target.lstrip("vV").replace(".", "")
        path = Path(f"k8s_upgrade_{src}_to_{tgt}_{ts}.md")
    path.write_text(content, encoding="utf-8")
    return path


def print_banner() -> None:
    banner = Text()
    banner.append("  ██╗██╗  ██╗( )███████╗\n", style="bold cyan")
    banner.append("  ██║╚██╗██╔╝ ╚╝██╔════╝\n", style="bold cyan")
    banner.append("  ██║ ╚███╔╝    ███████╗\n", style="bold cyan")
    banner.append("  ██║ ██╔██╗    ╚════██║\n", style="bold cyan")
    banner.append("  ██║██╔╝ ██╗   ███████║\n", style="bold cyan")
    banner.append("  ╚═╝╚═╝  ╚═╝   ╚══════╝\n", style="bold cyan")
    console.print(
        Panel(
            banner,
            subtitle="[dim]Kubernetes Upgrade Feasibility & Risk Analyzer[/]",
            border_style="cyan",
            padding=(0, 2),
        )
    )


# ── CLI ───────────────────────────────────────────────────────────────────────

@click.group()
def cli():
    """k8s-upgrade-analyzer — AI-powered Kubernetes upgrade risk assessment."""


@cli.command("analyze")
@click.option("--source", "-s", required=True, help="Source Kubernetes version, e.g. 1.25")
@click.option("--target", "-t", required=True, help="Target Kubernetes version, e.g. 1.28")
@click.option(
    "--cluster-data",
    "-d",
    type=click.Path(exists=True),
    default=None,
    help="Path to a text file containing pre-collected kubectl output. "
         "If omitted, the tool attempts to auto-collect via kubectl.",
)
@click.option(
    "--output", "-o", default=None, help="Save the report to this file path (default: auto-named .md)"
)
@click.option(
    "--no-save", is_flag=True, default=False, help="Print report to stdout only, do not save."
)
@click.option(
    "--model",
    default=None,
    help="Override the OpenAI model (default: env OPENAI_MODEL or gpt-4o).",
)
def analyze(source, target, cluster_data, output, no_save, model):
    """
    Run a full Kubernetes upgrade risk assessment.

    \b
    Examples:
      # Auto-collect kubectl data from the current context
      python k8s_analyzer.py analyze -s 1.25 -t 1.28

      # Use pre-collected kubectl output
      python k8s_analyzer.py analyze -s 1.25 -t 1.28 -d cluster_dump.txt

      # Save to a specific file
      python k8s_analyzer.py analyze -s 1.25 -t 1.28 -o report.md
    """
    print_banner()

    validate_upgrade_path(source, target)

    client = get_openai_client()
    chosen_model = model or os.getenv("OPENAI_MODEL", "gpt-4o")
    max_tokens = int(os.getenv("OPENAI_MAX_TOKENS", "8000"))

    # ── Gather cluster data ────────────────────────────────────────────────
    if cluster_data:
        console.rule("[bold]Loading cluster data from file")
        raw_data = Path(cluster_data).read_text(encoding="utf-8")
        console.print(f"  Loaded [cyan]{len(raw_data):,}[/] characters from [green]{cluster_data}[/]")
    else:
        console.rule("[bold]Auto-collecting cluster data via kubectl")
        console.print(
            "[yellow]Tip:[/] Pass [cyan]-d cluster_dump.txt[/] to skip live collection.\n"
        )
        kubectl_commands = [
            ("kubectl version", "kubectl version"),
            ("cluster-info", "kubectl cluster-info"),
            ("nodes", "kubectl get nodes -o wide"),
            ("namespaces", "kubectl get ns"),
            ("api-resources", "kubectl api-resources"),
            ("apiservices", "kubectl get apiservices"),
            ("all resources", "kubectl get all -A"),
            ("deployments", "kubectl get deploy -A -o wide"),
            ("statefulsets", "kubectl get sts -A"),
            ("daemonsets", "kubectl get ds -A"),
            ("jobs", "kubectl get jobs -A"),
            ("cronjobs", "kubectl get cronjobs -A"),
            ("CRDs", "kubectl get crd"),
            ("validating webhooks", "kubectl get validatingwebhookconfigurations"),
            ("mutating webhooks", "kubectl get mutatingwebhookconfigurations"),
            ("storage classes", "kubectl get storageclass"),
            ("PVCs", "kubectl get pvc -A"),
            ("ingresses", "kubectl get ingress -A"),
            ("network policies", "kubectl get networkpolicy -A"),
            ("pod disruption budgets", "kubectl get pdb -A"),
            ("resource quotas", "kubectl get resourcequota -A"),
            ("limit ranges", "kubectl get limitrange -A"),
            ("RBAC cluster roles", "kubectl get clusterrole | head -60"),
            ("node resource usage", "kubectl top nodes 2>/dev/null || echo 'metrics-server unavailable'"),
        ]
        raw_data = collect_kubectl_output(kubectl_commands)

    if not raw_data.strip():
        console.print("[red]Error:[/] No cluster data collected. Cannot proceed.")
        sys.exit(1)

    # ── Build prompt ───────────────────────────────────────────────────────
    user_prompt = USER_PROMPT_TEMPLATE.format(
        source_version=source,
        target_version=target,
        cluster_data=raw_data,
    )

    # ── Call OpenAI ────────────────────────────────────────────────────────
    console.rule("[bold]Running AI Assessment")
    console.print(
        f"  Model : [cyan]{chosen_model}[/]\n"
        f"  Path  : [yellow]{source}[/] → [green]{target}[/]\n"
        f"  Tokens: up to [cyan]{max_tokens:,}[/] output tokens"
    )

    report_text = ""
    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        TimeElapsedColumn(),
        console=console,
        transient=True,
    ) as progress:
        task = progress.add_task("Analyzing upgrade feasibility…", total=None)

        try:
            response = client.chat.completions.create(
                model=chosen_model,
                max_tokens=max_tokens,
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": user_prompt},
                ],
            )
            report_text = response.choices[0].message.content or ""
            progress.update(task, description="[green]Assessment complete.[/]")
        except Exception as exc:  # noqa: BLE001
            progress.stop()
            console.print(f"\n[bold red]OpenAI API error:[/] {exc}")
            sys.exit(1)

    if not report_text.strip():
        console.print("[red]Error:[/] OpenAI returned an empty response.")
        sys.exit(1)

    # ── Display report ─────────────────────────────────────────────────────
    console.rule("[bold green]Assessment Report")
    console.print(Syntax(report_text, "markdown", theme="monokai", word_wrap=True))

    # ── Save report ────────────────────────────────────────────────────────
    if not no_save:
        saved_path = save_report(report_text, source, target, output)
        console.rule()
        console.print(
            Panel(
                f"Report saved to [bold green]{saved_path}[/]",
                border_style="green",
                padding=(0, 2),
            )
        )

    # ── Usage stats ────────────────────────────────────────────────────────
    usage = getattr(response, "usage", None)
    if usage:
        tbl = Table(box=box.SIMPLE, show_header=False, padding=(0, 2))
        tbl.add_row("[dim]Prompt tokens[/]", str(usage.prompt_tokens))
        tbl.add_row("[dim]Completion tokens[/]", str(usage.completion_tokens))
        tbl.add_row("[dim]Total tokens[/]", str(usage.total_tokens))
        console.print(tbl)


@cli.command("dump")
@click.option("--output", "-o", default="cluster_dump.txt", show_default=True, help="Output file path.")
def dump(output):
    """
    Collect kubectl output and save it to a file for offline analysis.

    \b
    Example:
      python k8s_analyzer.py dump -o my_cluster.txt
      python k8s_analyzer.py analyze -s 1.25 -t 1.28 -d my_cluster.txt
    """
    print_banner()
    console.rule("[bold]Collecting cluster data")

    kubectl_commands = [
        ("kubectl version", "kubectl version"),
        ("cluster-info", "kubectl cluster-info"),
        ("nodes", "kubectl get nodes -o wide"),
        ("nodes yaml", "kubectl get nodes -o yaml"),
        ("namespaces", "kubectl get ns"),
        ("api-resources", "kubectl api-resources"),
        ("apiservices", "kubectl get apiservices"),
        ("all resources", "kubectl get all -A"),
        ("deployments", "kubectl get deploy -A -o wide"),
        ("statefulsets", "kubectl get sts -A"),
        ("daemonsets", "kubectl get ds -A"),
        ("jobs", "kubectl get jobs -A"),
        ("cronjobs", "kubectl get cronjobs -A"),
        ("CRDs", "kubectl get crd"),
        ("CRDs yaml", "kubectl get crd -o yaml"),
        ("validating webhooks", "kubectl get validatingwebhookconfigurations -o yaml"),
        ("mutating webhooks", "kubectl get mutatingwebhookconfigurations -o yaml"),
        ("storage classes", "kubectl get storageclass -o yaml"),
        ("PVs", "kubectl get pv"),
        ("PVCs", "kubectl get pvc -A"),
        ("ingresses", "kubectl get ingress -A"),
        ("network policies", "kubectl get networkpolicy -A"),
        ("pod disruption budgets", "kubectl get pdb -A"),
        ("resource quotas", "kubectl get resourcequota -A"),
        ("limit ranges", "kubectl get limitrange -A"),
        ("RBAC cluster roles", "kubectl get clusterrole"),
        ("RBAC cluster role bindings", "kubectl get clusterrolebinding"),
        ("node resource usage", "kubectl top nodes 2>/dev/null || echo 'metrics-server unavailable'"),
        ("pod resource usage", "kubectl top pods -A 2>/dev/null || echo 'metrics-server unavailable'"),
    ]

    raw_data = collect_kubectl_output(kubectl_commands)
    Path(output).write_text(raw_data, encoding="utf-8")

    console.print(
        Panel(
            f"Cluster data saved to [bold green]{output}[/]\n"
            f"Size: [cyan]{len(raw_data):,}[/] characters\n\n"
            f"Run analysis with:\n"
            f"  [cyan]python k8s_analyzer.py analyze -s <SOURCE> -t <TARGET> -d {output}[/]",
            border_style="green",
            padding=(1, 2),
        )
    )


@cli.command("version")
def version():
    """Show tool version and configuration."""
    print_banner()
    tbl = Table(box=box.SIMPLE, show_header=False, padding=(0, 2))
    tbl.add_row("Tool version", "1.0.0")
    tbl.add_row("OpenAI model", os.getenv("OPENAI_MODEL", "gpt-4o"))
    tbl.add_row("Max tokens", os.getenv("OPENAI_MAX_TOKENS", "8000"))
    tbl.add_row("Timeout", f"{os.getenv('OPENAI_TIMEOUT', '120')}s")
    api_key = os.getenv("OPENAI_API_KEY", "")
    key_status = (
        "[green]configured[/]"
        if api_key and not api_key.startswith("sk-your")
        else "[red]NOT SET[/]"
    )
    tbl.add_row("API key", key_status)
    console.print(tbl)


# ── Entrypoint ────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    cli()
