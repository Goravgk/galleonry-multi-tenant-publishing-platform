export function assertListResponse(data, resource) {
  if (
    Array.isArray(data) ||
    (data && Array.isArray(data.results))
  ) {
    return data;
  }

  throw new Error(`Invalid ${resource} response from server.`);
}

export function getListResults(data, resource) {
  const response = assertListResponse(data, resource);
  return Array.isArray(response) ? response : response.results;
}
