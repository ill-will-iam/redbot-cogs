import ast
import asyncio
import inspect
import io
import logging
import time
import traceback

import aiohttp
import discord
from redbot.core import commands
from redbot.core.utils import chat_formatting as cf

log = logging.getLogger("red.ownereval")


def clean_code(body):
    body = body.strip()
    if body.startswith("```") and body.endswith("```"):
        body = body[3:-3]
        if "\n" in body and body.split("\n", 1)[0].strip().lower() in ("", "py", "python", "python3"):
            body = body.split("\n", 1)[1]
        return inspect.cleandoc("\n" + body)
    if body.startswith("`") and body.endswith("`"):
        return body[1:-1].strip()
    return body


def compile_body(body):
    import textwrap

    tree = ast.parse("async def __run__():\n" + textwrap.indent(body or "pass", "    "), filename="<owner eval>")
    function = tree.body[0]
    # Automatically return a final expression, including a one-line expression.
    if function.body and isinstance(function.body[-1], ast.Expr):
        last = function.body[-1]
        function.body[-1] = ast.copy_location(ast.Return(value=last.value), last)
    return compile(ast.fix_missing_locations(tree), "<owner eval>", "exec")


class OwnerEval(commands.Cog):
    """Owner-only asynchronous Python evaluation. Not a sandbox."""

    def __init__(self, bot):
        self.bot = bot
        self._last = None
        self._lock = asyncio.Lock()

    @commands.command(name="eval", aliases=["pyeval"], hidden=True)
    @commands.is_owner()
    async def evaluate(self, ctx, *, body: str):
        """Execute Python as the bot owner. Results are delivered by DM."""
        # Explicit runtime check in addition to Red's permission check.
        if not await self.bot.is_owner(ctx.author):
            return
        if self._lock.locked():
            await ctx.send("An evaluation is already running.")
            return
        async with self._lock:
            code = clean_code(body)
            if not code:
                await ctx.send("Provide Python code to evaluate.")
                return
            # Confirm a private delivery channel exists before executing.
            try:
                dm = await ctx.author.create_dm()
                await dm.send("Running owner evaluation…", allowed_mentions=discord.AllowedMentions.none())
            except discord.HTTPException:
                await ctx.send("Enable DMs from the bot before using eval. No code was executed.")
                return
            log.info("Owner evaluation invoked by %s in guild %s", ctx.author.id, getattr(ctx.guild, "id", None))
            output = io.StringIO()
            env = {
                "ctx": ctx, "bot": self.bot, "author": ctx.author,
                "guild": ctx.guild, "channel": ctx.channel, "message": ctx.message,
                "discord": discord, "commands": commands, "asyncio": asyncio,
                "aiohttp": aiohttp, "cf": cf, "_": self._last,
            }
            start = time.perf_counter()
            error = None
            result = None
            try:
                exec(compile_body(code), env)
                # Redirect only print calls made through the evaluation's globals.
                # Do not replace process-wide sys.stdout across await points.
                def captured_print(*args, **kwargs):
                    if kwargs.get("file") is None:
                        kwargs["file"] = output
                    return print(*args, **kwargs)
                env["print"] = captured_print
                async def run():
                    value = await env["__run__"]()
                    if inspect.isawaitable(value):
                        value = await value
                    return value

                result = await asyncio.wait_for(run(), timeout=60)
                if result is not None:
                    self._last = result
            except asyncio.TimeoutError:
                error = "Evaluation exceeded the 60-second cooperative timeout."
            except Exception:
                error = traceback.format_exc()
            elapsed = time.perf_counter() - start
            parts = [output.getvalue().rstrip()]
            if error:
                parts.append(error)
            elif result is not None:
                try:
                    parts.append(repr(result))
                except Exception:
                    parts.append("<result repr failed>")
            text = "\n".join(part for part in parts if part) or "Completed with no output."
            status = f"{'Failed' if error else 'Completed'} in {elapsed:.3f}s"
            # Prevent accidental display of the active bot token in captured output.
            token = getattr(self.bot.http, "token", None)
            if isinstance(token, str) and token:
                text = text.replace(token, "[REDACTED BOT TOKEN]")
            try:
                if len(text) <= 1750 and "```" not in text:
                    await dm.send(f"{status}\n```py\n{text}\n```", allowed_mentions=discord.AllowedMentions.none())
                else:
                    data = text.encode("utf-8", errors="replace")
                    if len(data) > 1024 * 1024:
                        data = data[:1024 * 1024] + b"\n[Output truncated at 1 MiB]"
                    await dm.send(status, file=discord.File(io.BytesIO(data), filename="eval-output.txt"), allowed_mentions=discord.AllowedMentions.none())
            except discord.HTTPException:
                log.warning("Could not deliver eval output privately to owner %s", ctx.author.id)
                await ctx.send("Evaluation finished, but private output delivery failed.")
