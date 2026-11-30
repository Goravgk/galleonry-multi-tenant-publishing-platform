import dashboardApi from "./client";
import { getListResults } from "./response";

const requireValue = (value, label) => {
  if (typeof value !== "string" || !value.trim()) {
    throw new Error(`${label} is required.`);
  }

  return value.trim();
};

const membersEndpoint = (publicationSlug) =>
  `/publications/${encodeURIComponent(
    requireValue(publicationSlug, "Publication slug")
  )}/members/`;

export async function listMembers(publicationSlug) {
  const { data } = await dashboardApi.get(
    membersEndpoint(publicationSlug)
  );

  return getListResults(data, "members");
}

export async function inviteMember(publicationSlug, payload) {
  const email = requireValue(payload?.email, "Email");
  const role = payload?.role || "author";

  if (!["author", "editor"].includes(role)) {
    throw new Error("Member role must be author or editor.");
  }

  const { data } = await dashboardApi.post(
    membersEndpoint(publicationSlug),
    { email, role }
  );

  return data;
}

export async function updateMemberRole(
  publicationSlug,
  membershipId,
  role
) {
  const id = requireValue(membershipId, "Membership ID");

  if (!["author", "editor"].includes(role)) {
    throw new Error("Member role must be author or editor.");
  }

  const { data } = await dashboardApi.patch(
    `${membersEndpoint(publicationSlug)}${encodeURIComponent(id)}/`,
    { role }
  );

  return data;
}

export async function removeMember(publicationSlug, membershipId) {
  const id = requireValue(membershipId, "Membership ID");

  await dashboardApi.delete(
    `${membersEndpoint(publicationSlug)}${encodeURIComponent(id)}/`
  );

  return id;
}

export const membersApi = {
  listMembers,
  inviteMember,
  updateMemberRole,
  removeMember,
};

export default membersApi;
