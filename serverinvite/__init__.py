from .serverinvite import ServerInvite


async def setup(bot):
    await bot.add_cog(ServerInvite(bot))
