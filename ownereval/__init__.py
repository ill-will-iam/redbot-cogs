from .ownereval import OwnerEval


async def setup(bot):
    await bot.add_cog(OwnerEval(bot))
