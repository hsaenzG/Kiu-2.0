import { describe, expect, it } from "vitest";
import { mcpRemoteConfig } from "./content";

const URL = "https://bedrock-agentcore.us-east-1.amazonaws.com/runtimes/x/invocations?qualifier=DEFAULT";

describe("mcpRemoteConfig", () => {
  it("sin token usa la variable KIU_TOKEN", () => {
    const cfg = JSON.parse(mcpRemoteConfig(URL));
    expect(cfg.mcpServers.kiu.url).toBe(URL);
    expect(cfg.mcpServers.kiu.headers.Authorization).toBe("Bearer ${KIU_TOKEN}");
  });

  it("con token incluye el header completo y sigue siendo JSON valido", () => {
    const token = "eyJhbGciOiJSUzI1NiJ9.eyJzdWIiOiJ1In0.firma-de-prueba";
    const cfg = JSON.parse(mcpRemoteConfig(URL, token));
    expect(cfg.mcpServers.kiu.headers.Authorization).toBe(`Bearer ${token}`);
    expect(JSON.stringify(cfg)).not.toContain("KIU_TOKEN");
  });
});
