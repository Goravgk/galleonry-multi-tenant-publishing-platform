
import { useMemo, useState } from "react";

import {
  useMutation,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query";

import {
  AlertCircle,
  CheckCircle2,
  Mail,
  UserPlus,
  LoaderCircle,
  Lock,
  Trash2,
  Users,
} from "lucide-react";

import { useAuth } from "../../context/AuthContextValue";
import { useActivePublication } from "../../context/ActivePublicationContextValue";

import {
  listMembers,
  inviteMember,
  updateMemberRole,
  removeMember,
} from "../../api/members";

const ROLE_META = {
  Owner: {
    label: "OWNER",
    badgeClass:
      "bg-[#F2F0EB] text-[#141413] border-[#D4D2CC]",
  },

  Editor: {
    label: "EDITOR",
    badgeClass:
      "bg-blue-50 text-blue-800 border-blue-200",
  },

  Author: {
    label: "AUTHOR",
    badgeClass:
      "bg-zinc-100 text-zinc-700 border-zinc-300",
  },
};

function getErrorMessage(error) {
  const data = error?.response?.data;

  if (typeof data === "string") return data;

  if (data && typeof data === "object") {
    if (typeof data.detail === "string") {
      return data.detail;
    }

    if (
      Array.isArray(data.non_field_errors) &&
      data.non_field_errors.length
    ) {
      return data.non_field_errors.join(" ");
    }

    const messages = Object.entries(data).flatMap(
      ([field, value]) => {
        const values = Array.isArray(value)
          ? value
          : [value];

        return values
          .filter((item) => typeof item === "string")
          .map((item) =>
            field === "detail"
              ? item
              : `${field}: ${item}`
          );
      }
    );

    if (messages.length) return messages.join(" ");
  }

  return (
    error?.message ||
    "Something went wrong. Please try again."
  );
}

function getMemberRole(member) {
  const raw =
    member?.role ??
    member?.membership_role ??
    member?.membership?.role ??
    "author";

  const role = String(raw).toLowerCase();

  if (role === "owner") return "Owner";
  if (role === "editor") return "Editor";

  return "Author";
}

function getMemberId(member) {
  return (
    member?.id ??
    member?.membership_id ??
    member?.membership?.id ??
    null
  );
}

function getMemberUser(member) {
  if (member?.user && typeof member.user === "object") {
    return member.user;
  }

  if (member?.member && typeof member.member === "object") {
    return member.member;
  }

  return member || {};
}

function getMemberUserId(member) {
  const user = getMemberUser(member);

  return user?.id ?? member?.user_id ?? null;
}

function getMemberEmail(member) {
  const user = getMemberUser(member);

  return (
    member?.email ??
    member?.user_email ??
    user?.email ??
    ""
  );
}

function getMemberName(member) {
  const user = getMemberUser(member);

  const firstName =
    member?.first_name || user?.first_name || "";

  const lastName =
    member?.last_name || user?.last_name || "";

  const fullName =
    member?.full_name ||
    member?.user_full_name ||
    user?.full_name ||
    [firstName, lastName].filter(Boolean).join(" ").trim();

  return (
    fullName ||
    user?.name ||
    user?.username ||
    getMemberEmail(member).split("@")[0] ||
    "Unnamed member"
  );
}

function getJoinedDate(member) {
  return (
    member?.joined_at ??
    member?.created_at ??
    member?.date_joined ??
    member?.membership?.created_at ??
    null
  );
}

function getInitials(name) {
  const parts = String(name || "")
    .trim()
    .split(/\s+/)
    .filter(Boolean);

  if (!parts.length) return "TM";

  if (parts.length === 1) {
    return parts[0].slice(0, 2).toUpperCase();
  }

  return (
    parts[0][0] + parts[parts.length - 1][0]
  ).toUpperCase();
}

function formatDate(value) {
  if (!value) return "—";

  const date = new Date(value);

  if (Number.isNaN(date.getTime())) return "—";

  return new Intl.DateTimeFormat(undefined, {
    day: "2-digit",
    month: "short",
    year: "numeric",
  }).format(date);
}

function RoleBadge({ role }) {
  const meta = ROLE_META[role] || ROLE_META.Author;

  return (
    <span
      className={`inline-flex items-center rounded-[2px] border px-2 py-1 font-mono text-[10px] font-medium uppercase tracking-wider ${meta.badgeClass}`}
    >
      {meta.label}
    </span>
  );
}

function InlineError({ children }) {
  if (!children) return null;

  return (
    <div
      role="alert"
      className="flex items-start gap-2 border border-red-200 bg-red-50 p-3 text-sm text-red-700"
    >
      <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
      <span>{children}</span>
    </div>
  );
}

function InlineSuccess({ children }) {
  if (!children) return null;

  return (
    <div
      role="status"
      className="flex items-start gap-2 border border-emerald-200 bg-emerald-50 p-3 text-sm text-emerald-700"
    >
      <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0" />
      <span>{children}</span>
    </div>
  );
}

export default function Team() {
  const queryClient = useQueryClient();

  const { user } = useAuth();

  const {
    activePublication,
    activePublicationSlug,
    can,
  } = useActivePublication();

  const slug =
    activePublicationSlug || activePublication?.slug;

  const canView = Boolean(can?.("team:view"));
  const canInvite = Boolean(can?.("team:invite"));

  const canUpdateRole = Boolean(
    can?.("team:update_role")
  );

  const canRemove = Boolean(can?.("team:remove"));

  const [email, setEmail] = useState("");
  const [inviteRole, setInviteRole] = useState("author");
  const inviteRoleDescription =
    inviteRole === "editor"
      ? "Editors can review, edit and publish publication content."
      : "Authors can create and edit their own drafts for editorial review.";

  const [inviteError, setInviteError] = useState("");
  const [inviteSuccess, setInviteSuccess] = useState("");

  const [actionError, setActionError] = useState("");
  const [actionSuccess, setActionSuccess] = useState("");

  const [pendingRemoval, setPendingRemoval] = useState(null);

  const queryKey = useMemo(
    () => ["publication-members", slug],
    [slug]
  );

  const {
    data: rawMembers = [],
    isLoading,
    isError,
    error,
    refetch,
  } = useQuery({
    queryKey,
    queryFn: () => listMembers(slug),
    enabled: Boolean(slug && canView),
    staleTime: 30000,
  });

  const members = useMemo(() => {
    const list = Array.isArray(rawMembers)
      ? rawMembers
      : rawMembers?.results || rawMembers?.members || [];

    return list.map((member) => ({
      raw: member,
      id: getMemberId(member),
      userId: getMemberUserId(member),
      name: getMemberName(member),
      email: getMemberEmail(member),
      role: getMemberRole(member),
      joinedAt: getJoinedDate(member),
    }));
  }, [rawMembers]);

  const ownerCount = members.filter(
    (member) => member.role === "Owner"
  ).length;

  const refreshQueries = async () => {
    await queryClient.invalidateQueries({
      queryKey,
    });

    await queryClient.invalidateQueries({
      queryKey: ["publications"],
    });
  };

  const inviteMutation = useMutation({
    mutationFn: ({ email, role }) =>
      inviteMember(slug, { email, role }),

    onSuccess: async () => {
      setEmail("");
      setInviteRole("author");
      setInviteError("");

      setInviteSuccess(
        "Team member added successfully."
      );

      await refreshQueries();
    },

    onError: (error) => {
      setInviteSuccess("");
      setInviteError(getErrorMessage(error));
    },
  });

  const roleMutation = useMutation({
    mutationFn: ({ id, role }) =>
      updateMemberRole(slug, id, role),

    onSuccess: async () => {
      setActionError("");

      setActionSuccess(
        "Member role updated successfully."
      );

      await refreshQueries();
    },

    onError: (error) => {
      setActionSuccess("");
      setActionError(getErrorMessage(error));
    },
  });

  const removeMutation = useMutation({
    mutationFn: (id) => removeMember(slug, id),

    onSuccess: async () => {
      setPendingRemoval(null);
      setActionError("");

      setActionSuccess(
        "Member removed from publication successfully."
      );

      await refreshQueries();
    },

    onError: (error) => {
      setPendingRemoval(null);
      setActionSuccess("");
      setActionError(getErrorMessage(error));
    },
  });

  const handleInvite = (event) => {
    event.preventDefault();

    setInviteError("");
    setInviteSuccess("");

    const normalizedEmail = email.trim().toLowerCase();

    if (!normalizedEmail) {
      setInviteError(
        "Please enter an email address."
      );
      return;
    }

    const emailPattern = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

    if (!emailPattern.test(normalizedEmail)) {
      setInviteError(
        "Please enter a valid email address."
      );
      return;
    }

    inviteMutation.mutate({
      email: normalizedEmail,
      role: inviteRole,
    });
  };

  const handleRoleChange = (member, nextRole) => {
    setActionError("");
    setActionSuccess("");

    if (!canUpdateRole || !member.id) return;

    if (!["Author", "Editor"].includes(nextRole)) {
      return;
    }

    if (member.role === "Owner") {
      setActionError(
        "Owner roles cannot be changed here."
      );
      return;
    }

    if (
      member.userId != null &&
      user?.id != null &&
      String(member.userId) === String(user.id)
    ) {
      setActionError(
        "You cannot change your own membership role."
      );
      return;
    }

    roleMutation.mutate({
      id: member.id,
      role: nextRole.toLowerCase(),
    });
  };

  const handleRemove = () => {
    if (!pendingRemoval || !canRemove) return;

    const member = pendingRemoval;

    if (!member.id) {
      setActionError("Membership ID is missing.");
      setPendingRemoval(null);
      return;
    }

    if (
      member.userId != null &&
      user?.id != null &&
      String(member.userId) === String(user.id)
    ) {
      setActionError(
        "You cannot remove your own membership."
      );
      setPendingRemoval(null);
      return;
    }

    if (
      member.role === "Owner" &&
      ownerCount <= 1
    ) {
      setActionError(
        "The last Owner cannot be removed. Assign another Owner first."
      );

      setPendingRemoval(null);
      return;
    }

    removeMutation.mutate(member.id);
  };

  if (!slug) {
    return (
      <div className="border border-[#E5E5E3] bg-[#F7F7F5] p-6 text-sm text-[#6E6D68]">
        Select or create a publication to manage its team.
      </div>
    );
  }

  if (!canView) {
    return (
      <div className="border border-red-200 bg-red-50 p-6 text-sm text-red-700">
        You do not have permission to view this publication's team.
      </div>
    );
  }

  
return (
  <div className="w-full bg-white text-[#141413] antialiased">

        <main className="mx-auto flex w-full max-w-5xl flex-col gap-8 py-8">

          

          <section className="flex flex-col gap-3">

            <div>
              <div className="mb-2 flex items-center gap-2 text-xs uppercase tracking-wider text-[#6E6D68]">
                <Users className="h-3.5 w-3.5" />
                Publication workspace
              </div>

              <h1 className="font-serif text-3xl font-normal tracking-tight text-[#141413]">
                Team &amp; Collaborators
              </h1>

              <p className="mt-2 text-sm text-[#6E6D68]">
                Manage editorial permissions and newsroom access for{" "}
                <span className="font-medium text-[#141413]">
                  {activePublication?.name || slug}
                </span>.
              </p>
            </div>

          </section>

          

          {canInvite && (
            <section className="flex flex-col gap-4 rounded border border-[#E5E5E3] bg-[#F7F7F5] p-5">

              <div>
                <h2 className="text-sm font-semibold text-[#141413]">
                  Invite a collaborator
                </h2>

                <p className="mt-1 text-xs text-[#6E6D68]">
                  Add an existing registered user to this publication.
                </p>
              </div>

              <form
                onSubmit={handleInvite}
                className="flex flex-col items-stretch gap-3 sm:flex-row sm:items-end"
              >

                

                <div className="flex w-full min-w-0 flex-1 flex-col gap-1.5">

                  <label
                    htmlFor="member-email"
                    className="text-xs font-medium text-[#57534E]"
                  >
                    Email address
                  </label>

                  <div className="relative w-full">

                    <Mail className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-[#9E9C95]" />

                    <input
                      id="member-email"
                      type="email"
                      autoComplete="off"
                      value={email}
                      onChange={(event) => {
                        setEmail(event.target.value);
                        setInviteError("");
                        setInviteSuccess("");
                      }}
                      placeholder="colleague@example.com"
                      maxLength={254}
                      required
                      disabled={inviteMutation.isPending}
                      className={`w-full rounded border bg-white py-2.5 pl-10 pr-3 text-sm outline-none transition focus:border-[#141413] ${
                        inviteError
                          ? "border-[#B83A2D]"
                          : "border-[#E5E5E3]"
                      }`}
                    />

                  </div>

                  {inviteError && (
                    <p role="alert" className="text-xs text-[#B83A2D]">
                      {inviteError}
                    </p>
                  )}

                </div>

                

                <div className="w-full shrink-0 sm:w-40">

                  <label
                    htmlFor="member-role"
                    className="mb-1.5 block text-xs font-medium text-[#57534E]"
                  >
                    Role
                  </label>

                  <select
                    id="member-role"
                    value={inviteRole}
                    aria-describedby="member-role-description"
                    onChange={(event) =>
                      setInviteRole(event.target.value)
                    }
                    disabled={inviteMutation.isPending}
                    className="w-full rounded border border-[#E5E5E3] bg-white px-3 py-2.5 text-sm outline-none focus:border-[#141413]"
                  >
                    <option value="author">Author</option>
                    <option value="editor">Editor</option>
                  </select>

                </div>

                

                <button
                  type="submit"
                  disabled={inviteMutation.isPending}
                  className="inline-flex w-full shrink-0 items-center justify-center gap-2 rounded bg-[#141413] px-5 py-2.5 text-sm font-medium text-white transition hover:bg-[#B83A2D] disabled:cursor-not-allowed disabled:opacity-50 sm:w-auto"
                >
                  {inviteMutation.isPending ? (
                    <LoaderCircle className="h-4 w-4 animate-spin" />
                  ) : (
                    <UserPlus className="h-4 w-4" />
                  )}

                  {inviteMutation.isPending
                    ? "Adding..."
                    : "Add Collaborator"}
                </button>

              </form>

              <p
                id="member-role-description"
                className="text-xs leading-5 text-[#6E6D68]"
              >
                {inviteRoleDescription}
              </p>

              {inviteSuccess && (
                <InlineSuccess>{inviteSuccess}</InlineSuccess>
              )}

            </section>
          )}

          

          <section className="overflow-hidden rounded border border-[#E5E5E3] bg-white">

            

            <div className="flex flex-col justify-between gap-3 border-b border-[#E5E5E3] px-5 py-4 sm:flex-row sm:items-center">

              <div>
                <h2 className="flex items-center gap-2 font-medium text-[#141413]">
                  Collaborators
                  <span className="font-mono text-xs tabular-nums text-[#9E9C95]">
                    ({members.length})
                  </span>
                </h2>

                <p className="mt-1 text-sm text-[#6E6D68]">
                  People who have access to this publication.
                </p>
              </div>

            </div>

            

            <div className="space-y-2 px-5 pt-4">
              <InlineError>{actionError}</InlineError>
              <InlineSuccess>{actionSuccess}</InlineSuccess>
            </div>

            

            {isLoading ? (

              <div className="flex items-center justify-center gap-3 py-16 text-sm text-[#6E6D68]">
                <LoaderCircle className="h-5 w-5 animate-spin" />
                Loading team members...
              </div>

            ) : isError ? (

              

              <div className="p-10 text-center">

                <AlertCircle className="mx-auto mb-3 h-8 w-8 text-[#B83A2D]" />

                <p className="font-medium text-[#141413]">
                  Could not load team members.
                </p>

                <p className="mt-2 text-sm text-[#6E6D68]">
                  {getErrorMessage(error)}
                </p>

                <button
                  type="button"
                  onClick={() => refetch()}
                  className="mt-4 rounded bg-[#141413] px-4 py-2 text-sm font-medium text-white hover:bg-[#B83A2D]"
                >
                  Try Again
                </button>

              </div>

            ) : members.length === 0 ? (

              

              <div className="px-5 py-16 text-center">

                <Users className="mx-auto mb-3 h-10 w-10 text-[#C5C3BC]" />

                <h3 className="font-medium text-[#141413]">
                  No team members yet
                </h3>

                <p className="mt-2 text-sm text-[#6E6D68]">
                  Team members will appear here when they are added.
                </p>

              </div>

            ) : (

              

              <div className="overflow-x-auto">

                <table className="w-full min-w-[700px] border-collapse text-left">

                  <thead>
                    <tr className="border-b border-[#E5E5E3] bg-[#F7F7F5]">

                      <th className="px-5 py-3 text-xs font-medium text-[#6E6D68]">
                        Member
                      </th>

                      <th className="px-5 py-3 text-xs font-medium text-[#6E6D68]">
                        Role
                      </th>

                      <th className="px-5 py-3 text-xs font-medium text-[#6E6D68]">
                        Joined
                      </th>

                      <th className="px-5 py-3 text-right text-xs font-medium text-[#6E6D68]">
                        Actions
                      </th>

                    </tr>
                  </thead>

                  <tbody className="divide-y divide-[#E5E5E3]">

                    {members.map((member) => {

                      const isSelf =
                        member.userId != null &&
                        user?.id != null &&
                        String(member.userId) ===
                          String(user.id);

                      const isOwner =
                        member.role === "Owner";

                      const isSoleOwner =
                        isOwner && ownerCount <= 1;

                      const canModifyRole =
                        canUpdateRole &&
                        !isOwner &&
                        !isSelf;

                      const canDelete =
                        canRemove &&
                        !isSelf &&
                        !isSoleOwner;

                      const isUpdating =
                        roleMutation.isPending &&
                        String(roleMutation.variables?.id) ===
                          String(member.id);

                      const isRemoving =
                        removeMutation.isPending &&
                        String(removeMutation.variables) ===
                          String(member.id);

                      const name = member.name;
                      const initials = getInitials(name);

                      return (

                        <tr
                          key={
                            member.id ??
                            member.userId ??
                            member.email
                          }
                          className="bg-white transition-colors hover:bg-[#F7F7F5]"
                        >

                          

                          <td className="px-5 py-4">

                            <div className="flex items-center gap-3">

                              <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full border border-[#D4D2CC] bg-[#F2F0EB] text-xs font-medium text-[#141413]">
                                {initials}
                              </div>

                              <div className="min-w-0">

                                <div className="flex flex-wrap items-center gap-2">

                                  <p className="truncate text-sm font-medium text-[#141413]">
                                    {name}
                                  </p>

                                  {isSelf && (
                                    <span className="rounded border border-[#E4E4E7] bg-[#F4F4F5] px-1.5 py-0.5 text-[10px] text-[#6E6D68]">
                                      You
                                    </span>
                                  )}

                                </div>

                                <p className="truncate text-xs text-[#6E6D68]">
                                  {member.email || "No email available"}
                                </p>

                              </div>

                            </div>

                          </td>

                          

                          <td className="whitespace-nowrap px-5 py-4">

                            {canModifyRole ? (

                              <div className="flex items-center gap-2">

                                <select
                                  value={member.role.toLowerCase()}
                                  onChange={(event) =>
                                    handleRoleChange(
                                      member,
                                      event.target.value === "editor"
                                        ? "Editor"
                                        : "Author"
                                    )
                                  }
                                  disabled={
                                    isUpdating ||
                                    roleMutation.isPending
                                  }
                                  aria-label={`Change role for ${name}`}
                                  className="rounded border border-[#E5E5E3] bg-white px-2.5 py-1.5 text-xs font-medium text-[#141413] outline-none focus:border-[#141413] disabled:opacity-50"
                                >
                                  <option value="author">
                                    Author
                                  </option>

                                  <option value="editor">
                                    Editor
                                  </option>

                                </select>

                                {isUpdating && (
                                  <LoaderCircle className="h-4 w-4 animate-spin text-[#6E6D68]" />
                                )}

                              </div>

                            ) : (

                              <div className="flex items-center gap-2">

                                <RoleBadge role={member.role} />

                                {isSoleOwner && (
                                  <Lock
                                    className="h-3.5 w-3.5 text-[#6E6D68]"
                                    aria-label="Sole owner cannot be modified"
                                    title="Sole owner cannot be modified"
                                  />
                                )}

                              </div>

                            )}

                          </td>

                          

                          <td className="whitespace-nowrap px-5 py-4 font-mono text-xs tabular-nums text-[#6E6D68]">
                            {formatDate(member.joinedAt)}
                          </td>

                          

                          <td className="whitespace-nowrap px-5 py-4 text-right">

                            {canDelete ? (
                              pendingRemoval === member ? (
                                <div className="inline-flex items-center gap-2 text-xs">
                                  <span className="font-medium text-[#B83A2D]">
                                    Remove?
                                  </span>

                                  <button
                                    type="button"
                                    onClick={handleRemove}
                                    disabled={removeMutation.isPending}
                                    className="font-medium text-[#B83A2D] underline underline-offset-2 disabled:opacity-50"
                                  >
                                    {isRemoving ? "Removing..." : "Confirm"}
                                  </button>

                                  <button
                                    type="button"
                                    onClick={() => setPendingRemoval(null)}
                                    disabled={removeMutation.isPending}
                                    className="text-[#6E6D68] underline underline-offset-2 disabled:opacity-50"
                                  >
                                    Cancel
                                  </button>
                                </div>
                              ) : (
                                <button
                                  type="button"
                                  onClick={() => {
                                    setActionError("");
                                    setActionSuccess("");
                                    setPendingRemoval(member);
                                  }}
                                  disabled={removeMutation.isPending}
                                  title="Remove member"
                                  aria-label={`Remove ${name}`}
                                  className="inline-flex items-center gap-1.5 rounded px-2.5 py-1.5 text-xs font-medium text-[#6E6D68] transition hover:bg-red-50 hover:text-[#B83A2D] disabled:opacity-50"
                                >
                                  <Trash2 className="h-3.5 w-3.5" />
                                  Remove
                                </button>
                              )

                            ) : (

                              <span className="text-xs text-[#9E9C95]">

                                {isSelf
                                  ? "Your account"
                                  : isSoleOwner
                                    ? "Sole owner"
                                    : "—"}

                              </span>

                            )}

                          </td>

                        </tr>

                      );

                    })}

                  </tbody>

                </table>

              </div>

            )}

          </section>

        </main>
  </div>
);
}

