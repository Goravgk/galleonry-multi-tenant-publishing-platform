import { createContext, useContext } from "react";

export const ActivePublicationContext = createContext(null);

export function useActivePublication() {
  const context = useContext(ActivePublicationContext);

  if (!context) {
    throw new Error(
      "useActivePublication must be used within an ActivePublicationProvider."
    );
  }

  return context;
}
