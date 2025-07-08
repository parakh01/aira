"""
User Mapping Configuration
=========================

Maps device names to user profiles for the Aira voice assistant system.
This allows the server to identify users based on their device_name and 
apply appropriate validation and personalization.
"""

from src.server.user_profile import UserProfile
from typing import Dict, Optional

class UserMappingManager:
    """
    Manages the mapping between device names and user profiles.
    """
    
    def __init__(self):
        self.user_mappings: Dict[str, UserProfile] = {}
        self._initialize_default_mappings()
    
    def _initialize_default_mappings(self):
        """Initialize default user mappings."""
        # Example mappings - you can modify these or load from a config file
        
        # Kitchen device for Alice (5 years old) and parent Bob (30)
        kitchen_user = UserProfile(
            child_ages=[5], 
            child_names=["Alice"], 
            parents_age=[30], 
            parents_name=["Bob"]
        )
        
        # Living room device for multiple children
        living_room_user = UserProfile(
            child_ages=[4], 
            child_names=["Emma"], 
            parents_age=[28, 32], 
            parents_name=["Sarah", "Mike"]
        )
        
        # Bedroom device for older child
        bedroom_user = UserProfile(
            child_ages=[7], 
            child_names=["Max"], 
            parents_age=[35], 
            parents_name=["Lisa"]
        )
        
        # Add mappings using device_name as key
        self.user_mappings[kitchen_user.device_name] = kitchen_user
        self.user_mappings[living_room_user.device_name] = living_room_user
        self.user_mappings[bedroom_user.device_name] = bedroom_user
        
        # Add some alternative device name mappings for testing
        self.user_mappings["kitchen_assistant_pi"] = kitchen_user
        self.user_mappings["alice_bob"] = kitchen_user
        self.user_mappings["test_device"] = kitchen_user
        
    def get_user_by_device_name(self, device_name: str) -> Optional[UserProfile]:
        """
        Get user profile by device name.
        
        Args:
            device_name: The device name from client preferences
            
        Returns:
            UserProfile if found, None otherwise
        """
        return self.user_mappings.get(device_name)
    
    def add_user_mapping(self, device_name: str, user_profile: UserProfile):
        """
        Add a new user mapping.
        
        Args:
            device_name: The device name to map
            user_profile: The user profile to associate with the device
        """
        self.user_mappings[device_name] = user_profile
    
    def remove_user_mapping(self, device_name: str) -> bool:
        """
        Remove a user mapping.
        
        Args:
            device_name: The device name to remove
            
        Returns:
            True if removed, False if not found
        """
        if device_name in self.user_mappings:
            del self.user_mappings[device_name]
            return True
        return False
    
    def list_mappings(self) -> Dict[str, str]:
        """
        List all current mappings.
        
        Returns:
            Dictionary of device_name -> user info summary
        """
        mappings = {}
        for device_name, user_profile in self.user_mappings.items():
            child_info = f"{user_profile.child_names[0]} (age {user_profile.child_ages[0]})"
            parent_info = ", ".join(user_profile.parents_name) if user_profile.parents_name else "No parents"
            mappings[device_name] = f"Child: {child_info}, Parents: {parent_info}"
        return mappings
    
    def get_default_user(self) -> UserProfile:
        """
        Get a default user profile for unknown devices.
        
        Returns:
            Default UserProfile for safety
        """
        return UserProfile(
            child_ages=[5], 
            child_names=["Unknown"], 
            parents_age=[30], 
            parents_name=["Parent"]
        )

# Global instance for use across the application
user_mapping_manager = UserMappingManager()
