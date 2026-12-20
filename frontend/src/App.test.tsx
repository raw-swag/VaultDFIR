import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import App from "./App";

describe("App", () => {
  it("renders product name and tagline", () => {
    render(<App />);
    expect(screen.getByRole("heading", { name: "VaultDFIR" })).toBeInTheDocument();
    expect(
      screen.getByText("Every finding traceable. Every investigation reproducible.")
    ).toBeInTheDocument();
  });
});
