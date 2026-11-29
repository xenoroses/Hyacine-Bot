import discord
from discord.ext import commands
import json
import datetime
from datetime import timezone, timedelta
import time
from typing import Optional, Union
from redis_utils import rget_json, rset_json

GIF_DOMAINS = (
    "tenor.com",
    "giphy.com",
    "gfycat.com",
    "gifs.com",
    "imgur.com",
)

GIF_EXTENSIONS = (
    ".gif",
    ".gifv",
)

class InfrastructureEngine(commands.Cog):
    """
    Tier B & D: Internal infrastructure systems and advanced forensic mapping.
    Hardened for multi-permission environments and premium aesthetics.
    """
    def __init__(self, bot):
        self.bot = bot
        self._last_user_message_time: dict[tuple[int, int], float] = {}
        self._last_channel_speaker: dict[int, int] = {}
        self._last_warning_time: dict[tuple[int, int], float] = {}

    def _detect_violation(self, message: discord.Message) -> tuple[bool, str]:
        """Detect unauthorized content (GIFs, media, links, emojis, mass mentions)."""
        low_content = (message.content or "").lower()

        # 1. Attachments: files, videos, uploaded images, and uploaded GIFs
        if message.attachments:
            for att in message.attachments:
                ct = (att.content_type or "").lower()
                fn = att.filename.lower()
                if "gif" in ct or fn.endswith(GIF_EXTENSIONS):
                    return True, "GIF Animation Intercepted"
            return True, "Media Payload Intercepted"

        # 2. Stickers
        if message.stickers:
            return True, "Sticker Content Intercepted"

        # 3. Embeds: Tenor / Giphy GIF picker, video, or image embeds
        if message.embeds:
            for emb in message.embeds:
                emb_type = (emb.type or "").lower()
                if emb_type in ("gifv", "image", "video"):
                    return True, "GIF / Media Embed Intercepted"
                emb_url = (emb.url or "").lower()
                if any(dom in emb_url for dom in GIF_DOMAINS) or any(ext in emb_url for ext in GIF_EXTENSIONS):
                    return True, "GIF Animation Intercepted"
            return True, "Media / Embed Payload Intercepted"

        # 4. Content links to GIF providers
        if any(dom in low_content for dom in GIF_DOMAINS):
            return True, "GIF Animation Link Intercepted"

        # 5. Direct GIF file extensions
        if any(ext in low_content for ext in GIF_EXTENSIONS):
            return True, "GIF File Link Intercepted"

        # 6. Unauthorized external links
        if any(x in low_content for x in ["http://", "https://", "discord.gg/"]):
            return True, "Unauthorized External Linking"

        # 7. Mass mentions
        if len(message.mentions) > 1:
            return True, "Mass Mention Suppression"

        # 8. Emojis
        import re
        custom_emoji_pattern = re.compile(r'<a?:[a-zA-Z0-9_]+:[0-9]+>')
        unicode_emoji_pattern = re.compile(r'[\u2600-\u27BF]|[\U0001F000-\U0001FAFF]')
        if custom_emoji_pattern.search(message.content) or unicode_emoji_pattern.search(message.content):
            return True, "Emoji Transmission Blocked"

        return False, ""

    async def _handle_message_interception(self, message: discord.Message) -> bool:
        if message.author.bot or not message.guild: return False
        if message.author.id == message.guild.owner_id: return False

        key = f"containment:{message.guild.id}:{message.author.id}"
        contained = await self._safe_rget(key)
        if not contained.get("active"):
            self._last_channel_speaker[message.channel.id] = message.author.id
            return False

        now = time.time()
        pair = (message.guild.id, message.author.id)

        # Phase 1: Content Violations (GIFs, Media, Links, Mentions, Emojis)
        is_violation, violation_reason = self._detect_violation(message)
        if is_violation:
            try:
                await message.delete()
            except Exception:
                pass

            warn_key = (message.channel.id, message.author.id)
            if (now - self._last_warning_time.get(warn_key, 0.0)) > 8.0:
                self._last_warning_time[warn_key] = now
                try:
                    report = discord.Embed(
                        title="⌬ 𝒞ℴ𝓃𝓉𝒶𝒾𝓃𝓂ℯ𝓃𝓉 𝒫𝓇ℴ𝓉ℴ𝒸ℴ𝓁 𝒯𝓇𝒾ℊℊℯ𝓇ℯ𝒹",
                        description=f"Action intercepted from {message.author.mention}.\n**Violation:** `{violation_reason}`",
                        color=0xE67E22
                    )
                    report.set_footer(text="Hyacine Sentinel Enforcement")
                    await self._send_embed(message.channel, report, fallback_text=f"{message.author.mention}, action intercepted: **{violation_reason}**", delete_after=6.0)
                except Exception:
                    pass
            return True

        # Phase 2: Anti-Spam (Continuous Rate Cooldown & Consecutive Flood)
        last_msg_time = self._last_user_message_time.get(pair, 0.0)
        time_since_last = now - last_msg_time
        is_spam = False
        spam_reason = ""

        if time_since_last < 5.0:
            is_spam = True
            spam_reason = "Continuous Message Spam Prohibited (Cool-down Active)"
        elif self._last_channel_speaker.get(message.channel.id) == message.author.id and time_since_last < 10.0:
            is_spam = True
            spam_reason = "Continuous Message Spam Prohibited (Consecutive Messages Blocked)"

        if is_spam:
            try:
                await message.delete()
            except Exception:
                pass

            warn_key = (message.channel.id, message.author.id)
            if (now - self._last_warning_time.get(warn_key, 0.0)) > 8.0:
                self._last_warning_time[warn_key] = now
                try:
                    report = discord.Embed(
                        title="⌬ 𝒞ℴ𝓃𝓉𝒶𝒾𝓃𝓂ℯ𝓃𝓉 𝒫𝓇ℴ𝓉ℴ𝒸ℴ𝓁 𝒯𝓇𝒾ℊℊℯ𝓇ℯ𝒹",
                        description=f"Action intercepted from {message.author.mention}.\n**Violation:** `{spam_reason}`",
                        color=0xE67E22
                    )
                    report.set_footer(text="Hyacine Sentinel Enforcement")
                    await self._send_embed(message.channel, report, fallback_text=f"{message.author.mention}, action intercepted: **{spam_reason}**", delete_after=6.0)
                except Exception:
                    pass
            return True

        self._last_user_message_time[pair] = now
        self._last_channel_speaker[message.channel.id] = message.author.id
        return False

    async def _safe_rget(self, key):
        return await rget_json(self.bot, key) or {}
        
    async def _safe_rset(self, key, val):
        await rset_json(self.bot, key, val)

    async def _send_embed(self, dest: Union[discord.abc.Messageable, commands.Context], embed: discord.Embed, ephemeral: bool = False, fallback_text: Optional[str] = None, delete_after: Optional[float] = None):
        """Standardized robust response handler for all engines."""
        send_method = dest.send if hasattr(dest, "send") else dest
        supports_ephemeral = isinstance(dest, (commands.Context, discord.Interaction)) or (hasattr(dest, "interaction") and dest.interaction)

        try:
            if supports_ephemeral:
                await send_method(embed=embed, ephemeral=ephemeral, delete_after=delete_after)
            else:
                await send_method(embed=embed, delete_after=delete_after)
        except discord.Forbidden:
            content = fallback_text or embed.description or "Action Processing..."
            header = "⌬ ⟡ **𝒮𝓎𝓈𝓉ℯ𝓂 𝒜𝓊𝒹𝒾𝓉 (𝒫𝓁𝒶𝒾𝓃-𝒯ℯ𝓍𝓉 ℳℴ𝒹ℯ)**\n"
            
            # Smart Check: Only suggest Embed Links if it's actually missing
            perms = dest.permissions_for(dest.guild.me) if hasattr(dest, "permissions_for") else None
            footer = ""
            if perms and not perms.embed_links:
                footer = "\n*Note: Enable 'Embed Links' for rich telemetry.*"
            
            # Extract mentions so they resolve outside the code block
            import re
            mentions = re.findall(r'<@(?:!|&)?\d+>|<#\d+>', content)
            mention_prefix = " ".join(mentions) + " " if mentions else ""
            clean_content = content
            for m in mentions:
                clean_content = clean_content.replace(m, "").replace("  ", " ").strip(" ,:;")

            fallback_msg = f"{header}{mention_prefix}```fix\n⌬ {clean_content}\n``` {footer}"
            try:
                if supports_ephemeral:
                    await send_method(fallback_msg, ephemeral=ephemeral, delete_after=delete_after)
                else:
                    await send_method(fallback_msg, delete_after=delete_after)
            except:
                pass
        except Exception as e:
            pass

    async def _check_hierarchy(self, ctx, member):
        """Unified rank check with robust response. Premium Aesthetics."""
        if not isinstance(member, discord.Member): return True
        
        error_msg = None
        if member.top_role >= ctx.author.top_role and ctx.author.id != ctx.guild.owner_id:
             error_msg = "𝒜𝒰𝒯ℋ𝒪ℛℐ𝒯𝒴 𝒟ℰ𝒩ℐℰ𝒟: Subject ranks equal to or above your authority."
        elif member.id == ctx.guild.owner_id:
             error_msg = "𝒮𝒪𝒱ℰℛℰℐ𝒢𝒩 ℐℳℳ𝒰𝓝ℐ𝒯𝒴: Owner cannot be processed."
        elif member.top_role >= ctx.me.top_role:
             error_msg = "𝒮ℋℐℰℒ𝒟 𝒟ℰ𝒯ℰ𝒞⒯ℰ𝒟: Subject's neural shielding (Role Rank) is higher than mine."

        if error_msg:
            embed = discord.Embed(description=f"⌬ ⟡ **{error_msg}**", color=0x2B2D31)
            await self._send_embed(ctx, embed, ephemeral=True, fallback_text=error_msg)
            return False
        return True

    @commands.hybrid_command(name="contain", description="Soft containment mode: Limit user capabilities (links, media, mentions, emojis).")
    @commands.has_permissions(manage_messages=True)
    async def contain(self, ctx: commands.Context, user: discord.Member):
        await ctx.defer()
        if user.id == ctx.guild.owner_id:
            return await self._send_embed(ctx, discord.Embed(description="⌬ ⟡ **The Sovereign (Owner) is immune to containment protocols.**"), ephemeral=True)
            
        if not await self._check_hierarchy(ctx, user): return

        key = f"containment:{ctx.guild.id}:{user.id}"
        contained = await self._safe_rget(key)

        if contained.get("active"):
            await self._safe_rset(key, {"active": False})
            self._last_user_message_time.pop((ctx.guild.id, user.id), None)
            embed = discord.Embed(title="🔓 𝒞ℴ𝓃𝓉𝒶𝒾𝓃𝓂ℯ𝓃𝓉 ℒ𝒾𝒻𝓉ℯ𝒹", description=f"**{user.display_name}** has been restored to standard permissions.", color=0x2ECC71)
        else:
            await self._safe_rset(key, {"active": True, "timestamp": datetime.datetime.now(timezone.utc).isoformat()})
            embed = discord.Embed(title="❖ 𝒞ℴ𝓃𝓉𝒶𝒾𝓃𝓂ℯ𝓃𝓉 𝒞ℴ𝓇ℯ", description=f"**{user.display_name}** is now under **𝒮ℴ𝒻𝓉-𝒞ℴ𝓃𝓉𝒶𝒾𝓃𝓂ℯ𝓃𝓉 𝒫𝓇ℴ𝓉ℴ𝒸ℴ𝓁**.", color=0xE67E22)
            embed.add_field(
                name="Neural Dampeners Active",
                value=(
                    "• Links: **Vaporized**\n"
                    "• Mentions: **Limited**\n"
                    "• Media: **Intercepted**\n"
                    "• Emojis & Stickers: **Suppressed**\n"
                    "• Message Flow: **Continuous Spam Prohibited**"
                ),
                inline=False
            )
            if user.display_avatar: embed.set_thumbnail(url=user.display_avatar.url)
            
        await self._send_embed(ctx, embed, fallback_text=f"𝒞ℴ𝓃𝓉𝒶𝒾𝓃𝓂ℯ𝓃𝓉 Protocol Updated for {user.display_name}.")

    @commands.Cog.listener()
    async def on_message(self, message: discord.Message):
        await self._handle_message_interception(message)

    @commands.Cog.listener()
    async def on_message_edit(self, before: discord.Message, after: discord.Message):
        await self._handle_message_interception(after)

async def setup(bot):
    if "InfrastructureEngine" not in bot.cogs:
        await bot.add_cog(InfrastructureEngine(bot))
