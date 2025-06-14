class UserProfile:
    """
    A class to represent a child's profile for a voice assistant designed for preschool children.
    """
    def __init__(self, child_ages, child_names, parents_age=[], parents_name=[]):
        self.child_ages = child_ages
        self.child_names = child_names
        if len(child_names) > 1:
            raise ValueError("Only one child name is allowed for this profile.")
        self.parents_age = parents_age
        self.parents_name = parents_name