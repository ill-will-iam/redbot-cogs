"""Private, owner-only server invitation commands for Red V3."""

import discord
from redbot.core import commands
from redbot.core.bot import Red


class ServerInvite(commands.Cog):
    """List the bot's servers and request short-lived invitations in DMs."""

    __red_end_user_data_statement__ = "This cog does not persistently store user data."
    MAX_AGE = 600

    def __init__(self, bot: Red):
        self.bot = bot

    async def cog_check(self, ctx: commands.Context) -> bool:
        # Enforce both checks independently of Red's Permissions rules.
        return ctx.guild is None and await self.bot.is_owner(ctx.author)

    @staticmethod
    def _name(guild: discord.Guild) -> str:
        return discord.utils.escape_markdown(discord.utils.escape_mentions(guild.name))

    async def _show_servers(self, ctx: commands.Context, guilds, heading: str):
        if not guilds:
            await ctx.send("No matching servers found.")
            return
        lines = [f"**{heading} ({len(guilds)})**"]
        for guild in sorted(guilds, key=lambda g: (g.name.casefold(), g.id)):
            suffix = " — unavailable" if guild.unavailable else ""
            line = f"{self._name(guild)} — `{guild.id}`{suffix}"
            if sum(len(x) + 1 for x in lines) + len(line) > 1800:
                await ctx.send("\n".join(lines), allowed_mentions=discord.AllowedMentions.none())
                lines = []
            lines.append(line)
        if lines:
            await ctx.send("\n".join(lines), allowed_mentions=discord.AllowedMentions.none())

    @commands.command(name="serverlist", aliases=["fatservers"], hidden=True)
    @commands.is_owner()
    async def serverlist(self, ctx: commands.Context):
        """List the servers Fatboy is currently in. DM only."""
        await self._show_servers(ctx, self.bot.guilds, "Fatboy's servers")

    @commands.command(name="serverinvite", aliases=["getinvite", "sinvite"], hidden=True)
    @commands.is_owner()
    @commands.cooldown(3, 30, commands.BucketType.user)
    async def serverinvite(self, ctx: commands.Context, *, server: str = ""):
        """Create a single-use server invite by ID or name. DM only."""
        query = server.strip()
        if not query:
            await self._show_servers(ctx, self.bot.guilds, "Fatboy's servers")
            return

        if query.isascii() and query.isdecimal() and len(query) <= 20:
            guild = self.bot.get_guild(int(query))
            matches = [guild] if guild is not None else []
        else:
            folded = query.casefold()
            matches = [g for g in self.bot.guilds if g.name.casefold() == folded]
            if not matches:
                matches = [g for g in self.bot.guilds if folded in g.name.casefold()]

        if len(matches) != 1:
            await self._show_servers(ctx, matches, "Matching servers — use an ID")
            return

        guild = matches[0]
        if guild.unavailable or guild.me is None:
            await ctx.send("That server is currently unavailable to Fatboy.")
            return

        # Prefer the configured rules/system channel, then public text channels.
        # Never choose an age-restricted or @everyone-hidden channel.
        candidates = [guild.rules_channel, guild.system_channel, *guild.text_channels]
        seen = set()
        attempted = False
        for channel in candidates:
            if not isinstance(channel, discord.TextChannel) or channel.id in seen:
                continue
            seen.add(channel.id)
            if channel.is_nsfw() or not channel.permissions_for(guild.default_role).view_channel:
                continue
            perms = channel.permissions_for(guild.me)
            if not (perms.view_channel and perms.create_instant_invite):
                continue
            attempted = True
            try:
                invite = await channel.create_invite(
                    max_age=self.MAX_AGE,
                    max_uses=1,
                    temporary=False,
                    unique=True,
                    reason=f"ServerInvite requested by bot owner {ctx.author.id}",
                )
            except discord.Forbidden:
                continue
            except discord.HTTPException:
                await ctx.send("Discord could not create the invite. Try again later.")
                return

            await ctx.send(
                f"**Server:** {self._name(guild)}\n"
                f"**Invite:** {invite.url}\n"
                "Expires in 10 minutes or after one use.",
                allowed_mentions=discord.AllowedMentions.none(),
            )
            return

        if attempted:
            await ctx.send("Discord denied invite creation in the eligible channels.")
        else:
            await ctx.send("Fatboy has no eligible public text channel with Create Invite permission in that server.")
