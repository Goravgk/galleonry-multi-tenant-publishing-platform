export function getPublicationsErrorMessage(error) {
  if (!error) return "";

  const message =
    typeof error.message === "string" ? error.message : "";
  const isTimeout =
    error.code === "ECONNABORTED" ||
    error.code === "ETIMEDOUT" ||
    /timeout of \d+ms exceeded/i.test(message);

  if (isTimeout) {
    return "The server took too long to respond. Please check your connection and try again.";
  }

  if (
    message.toLowerCase() === "network error" ||
    (error.isAxiosError && !error.response)
  ) {
    return "Unable to connect to the server. Please check your connection and try again.";
  }

  if (error.isAxiosError) {
    const detail = error.response?.data?.detail;
    return typeof detail === "string" && detail.trim()
      ? detail
      : "We couldn't retrieve your publication information. Please try again.";
  }

  return (
    message ||
    "We couldn't retrieve your publication information. Please try again."
  );
}
