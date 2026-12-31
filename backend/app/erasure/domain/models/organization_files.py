from dataclasses import dataclass, field


@dataclass(frozen=True)
class OrganizationFiles:
    """Files on the disk, by what names them there. Only the database says whose they are."""

    proof_folders: set[str] = field(default_factory=set)
    report_filenames: set[str] = field(default_factory=set)
    media_tokens: set[str] = field(default_factory=set)
    moodboard_tokens: set[str] = field(default_factory=set)
    logo_tokens: set[str] = field(default_factory=set)

    def without(self, others: "OrganizationFiles") -> "OrganizationFiles":
        return OrganizationFiles(
            proof_folders=self.proof_folders - others.proof_folders,
            report_filenames=self.report_filenames - others.report_filenames,
            media_tokens=self.media_tokens - others.media_tokens,
            moodboard_tokens=self.moodboard_tokens - others.moodboard_tokens,
            logo_tokens=self.logo_tokens - others.logo_tokens,
        )
