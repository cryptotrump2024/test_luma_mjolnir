"""Luma DealFlow — User Profile & Template Configuration
Per-user settings for outreach templates, signatures, and roles.
Supports a team of up to 5 users with different outreach personas.
"""

from __future__ import annotations

import json
import logging
import os
from typing import Any, Dict, List, Optional

from app.core.config import get_settings

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Default user profiles
# ---------------------------------------------------------------------------

DEFAULT_PROFILES: Dict[str, Dict[str, Any]] = {
    "luis": {
        "name": "Luis",
        "email": "luis@lumadesk.com",
        "title": "Managing Partner",
        "signature": "Luis | Luma Capital",
        "telegram_handle": "",
        "calendar_link": "https://cal.com/luis",
        "tone": "peer-to-peer operator. Confident, specific, non-templated.",
        "pillar_specialties": ["otc", "primary", "secondaries"],
        "role": "principal",  # principal | triage | ops
        "outbound_enabled": True,
        "telegram_notifications": True,
    },
    "paul": {
        "name": "Paul",
        "email": "paul@lumadesk.com",
        "title": "Deal Origination",
        "signature": "Paul | Luma Capital",
        "telegram_handle": "",
        "calendar_link": "https://cal.com/paul",
        "tone": "friendly, direct, relationship-focused",
        "pillar_specialties": ["lending", "liquidation"],
        "role": "triage",
        "outbound_enabled": True,
        "telegram_notifications": False,
    },
}

# Valid role values
VALID_ROLES = {"principal", "triage", "ops"}


class UserProfile:
    """A single team member's profile and template configuration."""

    def __init__(self, user_id: str, data: dict) -> None:
        self.user_id: str = user_id
        self.name: str = data.get("name", user_id)
        self.email: str = data.get("email", "")
        self.title: str = data.get("title", "")
        self.signature: str = data.get("signature", self.name)
        self.telegram_handle: str = data.get("telegram_handle", "")
        self.calendar_link: str = data.get("calendar_link", "")
        self.tone: str = data.get("tone", "professional, direct")
        self.pillar_specialties: List[str] = data.get("pillar_specialties", [])
        self.role: str = data.get("role", "triage")
        self.outbound_enabled: bool = data.get("outbound_enabled", True)
        self.telegram_notifications: bool = data.get("telegram_notifications", False)
        self.access_role: str = data.get("access_role", "editor")
        self.password_hash: str = data.get("password_hash", "")

        # Validate role
        if self.role not in VALID_ROLES:
            logger.warning(
                "Invalid role '%s' for user '%s'. Defaulting to 'triage'.",
                self.role,
                user_id,
            )
            self.role = "triage"

    # ------------------------------------------------------------------
    # Rendering helpers
    # ------------------------------------------------------------------

    def render_signature(self) -> str:
        """Return a formatted email signature block.

        Returns:
            Signature string with newlines.
        """
        lines = [f"\n{self.signature}"]
        if self.title:
            lines.append(self.title)
        if self.calendar_link:
            lines.append(f"Book a call: {self.calendar_link}")
        return "\n".join(lines) + "\n"

    # ------------------------------------------------------------------
    # Serialization
    # ------------------------------------------------------------------

    def to_dict(self) -> Dict[str, Any]:
        """Export profile as a JSON-compatible dict.

        Returns:
            Dict with all profile fields.
        """
        return {
            "user_id": self.user_id,
            "name": self.name,
            "email": self.email,
            "title": self.title,
            "signature": self.signature,
            "telegram_handle": self.telegram_handle,
            "calendar_link": self.calendar_link,
            "tone": self.tone,
            "pillar_specialties": self.pillar_specialties,
            "role": self.role,
            "outbound_enabled": self.outbound_enabled,
            "telegram_notifications": self.telegram_notifications,
            "access_role": self.access_role,
            "password_hash": self.password_hash,
        }


class UserProfileManager:
    """Manages all user profiles for the team. Supports up to 5 users."""

    MAX_USERS = 5

    def __init__(self) -> None:
        self._profiles: Dict[str, UserProfile] = {}
        self._load_profiles()

    # ------------------------------------------------------------------
    # Persistence
    # ------------------------------------------------------------------

    def _load_profiles(self) -> None:
        """Load from users.json if it exists, else fall back to defaults."""
        json_path = os.path.join(os.path.dirname(__file__), "users.json")

        if os.path.exists(json_path):
            try:
                with open(json_path, encoding="utf-8") as fh:
                    data = json.load(fh)
                if not isinstance(data, dict):
                    raise ValueError("users.json must contain a JSON object")
                for uid, profile_data in data.items():
                    self._profiles[uid] = UserProfile(uid, profile_data)
                logger.info(
                    "Loaded %d user profiles from users.json",
                    len(self._profiles),
                )
                return
            except (json.JSONDecodeError, OSError, ValueError, TypeError) as exc:
                logger.error("Failed to load users.json: %s", exc)

        # Fall back to hardcoded defaults
        for uid, profile_data in DEFAULT_PROFILES.items():
            self._profiles[uid] = UserProfile(uid, profile_data)
        logger.info(
            "Loaded %d default user profiles",
            len(self._profiles),
        )

    def save(self) -> None:
        """Persist current profiles to users.json."""
        json_path = os.path.join(os.path.dirname(__file__), "users.json")
        try:
            data = {uid: profile.to_dict() for uid, profile in self._profiles.items()}
            with open(json_path, "w", encoding="utf-8") as fh:
                json.dump(data, fh, indent=2)
            logger.info("Saved %d user profiles to %s", len(self._profiles), json_path)
        except OSError as exc:
            logger.error("Failed to save user profiles: %s", exc)
            raise

    # ------------------------------------------------------------------
    # Queries
    # ------------------------------------------------------------------

    def get(self, user_id: str) -> Optional[UserProfile]:
        """Fetch a user profile by ID.

        Args:
            user_id: Unique user identifier.

        Returns:
            UserProfile or None if not found.
        """
        return self._profiles.get(user_id)

    def get_principal(self) -> Optional[UserProfile]:
        """Return the principal user (first one with role=principal).

        Returns:
            UserProfile of the principal, or None.
        """
        for profile in self._profiles.values():
            if profile.role == "principal":
                return profile
        return None

    def get_triage_users(self) -> List[UserProfile]:
        """Return all triage-role users.

        Returns:
            List of UserProfile objects with role='triage'.
        """
        return [p for p in self._profiles.values() if p.role == "triage"]

    def get_ops_users(self) -> List[UserProfile]:
        """Return all ops-role users.

        Returns:
            List of UserProfile objects with role='ops'.
        """
        return [p for p in self._profiles.values() if p.role == "ops"]

    def get_by_pillar(self, pillar: str) -> List[UserProfile]:
        """Find users who specialize in a given pillar.

        Args:
            pillar: Pillar name to search for.

        Returns:
            List of matching UserProfile objects.
        """
        return [
            p for p in self._profiles.values() if pillar in p.pillar_specialties
        ]

    def list_users(self) -> List[str]:
        """Return all registered user IDs.

        Returns:
            List of user ID strings.
        """
        return list(self._profiles.keys())

    # ------------------------------------------------------------------
    # Mutations
    # ------------------------------------------------------------------

    def add_user(self, user_id: str, data: dict) -> UserProfile:
        """Add a new user profile.

        Args:
            user_id: Unique identifier for the new user.
            data: Profile data dict.

        Returns:
            The newly created UserProfile.

        Raises:
            ValueError: If MAX_USERS limit would be exceeded.
            ValueError: If user_id already exists.
        """
        if user_id in self._profiles:
            raise ValueError(f"User '{user_id}' already exists")
        if len(self._profiles) >= self.MAX_USERS:
            raise ValueError(f"Maximum {self.MAX_USERS} users allowed")

        self._profiles[user_id] = UserProfile(user_id, data)
        self.save()
        logger.info("Added user profile: %s", user_id)
        return self._profiles[user_id]

    def update_user(self, user_id: str, data: dict) -> Optional[UserProfile]:
        """Update an existing user profile (partial update).

        Args:
            user_id: ID of the user to update.
            data: Dict of fields to update.

        Returns:
            Updated UserProfile, or None if user not found.
        """
        if user_id not in self._profiles:
            return None

        existing = self._profiles[user_id].to_dict()
        existing.update(data)
        self._profiles[user_id] = UserProfile(user_id, existing)
        self.save()
        logger.info("Updated user profile: %s", user_id)
        return self._profiles[user_id]

    def remove_user(self, user_id: str) -> bool:
        """Remove a user profile.

        Args:
            user_id: ID of the user to remove.

        Returns:
            True if removed, False if not found.
        """
        if user_id in self._profiles:
            del self._profiles[user_id]
            self.save()
            logger.info("Removed user profile: %s", user_id)
            return True
        return False

    # ------------------------------------------------------------------
    # Sequence integration
    # ------------------------------------------------------------------

    def render_sequence_for_user(
        self,
        user_id: str,
        variant: str,
        touch: int,
        **kwargs: Any,
    ) -> Dict[str, Any]:
        """Fetch and personalize an email sequence for a specific user.

        Looks up the user's profile and injects name, calendar link, and title
        into template placeholders.

        Args:
            user_id: User to personalize for.
            variant: Sequence variant name.
            touch: Touch number in the sequence.
            **kwargs: Additional context for the sequence.

        Returns:
            Dict with 'subject' and 'body' keys.
        """
        profile = self.get(user_id)
        if profile is None:
            profile = self.get_principal() or list(self._profiles.values())[0]
            logger.debug(
                "User '%s' not found; falling back to '%s'",
                user_id,
                profile.user_id,
            )

        try:
            from app.outreach.sequences import get_sequence
            sequence = get_sequence(variant, touch, **kwargs)
        except ImportError:
            logger.warning("app.outreach.sequences not available; returning placeholder")
            sequence = {
                "subject": f"Re: {variant} — Touch {touch}",
                "body": kwargs.get("body", ""),
            }

        body = sequence.get("body", "")
        body = body.replace("{{sender_name}}", profile.name)
        body = body.replace("{{calendar_link}}", profile.calendar_link)
        body = body.replace("{{sender_title}}", profile.title)
        body = body.replace("{{sender_signature}}", profile.signature)

        subject = sequence.get("subject", "")
        subject = subject.replace("{{sender_name}}", profile.name)

        return {"subject": subject, "body": body}


# Singleton
_manager: Optional[UserProfileManager] = None


def get_user_manager() -> UserProfileManager:
    """Get the singleton UserProfileManager instance.

    Returns:
        UserProfileManager singleton.
    """
    global _manager  # noqa: PLW0603
    if _manager is None:
        _manager = UserProfileManager()
    return _manager
