import { describe, expect, it } from "vitest";
import { landingFor } from "@/lib/auth/session";

describe("landingFor", () => {
  it("sends each role to its own space when nothing was requested", () => {
    expect(landingFor("candidate", null)).toBe("/candidate");
    expect(landingFor("iit_manager", null)).toBe("/manager");
  });

  it("ignores a candidate page requested before a staff login", () => {
    expect(landingFor("iit_manager", "/candidate#entretien")).toBe("/manager");
    expect(landingFor("interviewer", "/candidate?program=abc#preinscription")).toBe("/manager");
  });

  it("ignores a staff tool the role does not have", () => {
    expect(landingFor("interviewer", "/manager/catalog")).toBe("/manager");
    expect(landingFor("advisor", "/manager/equivalence-reports")).toBe("/manager");
    expect(landingFor("interviewer", "/manager/appointments")).toBe("/manager/appointments");
    expect(landingFor("admin", "/manager/catalog")).toBe("/manager/catalog");
  });

  it("ignores a staff page requested before a candidate login", () => {
    expect(landingFor("candidate", "/manager/preregistrations?dossier=1")).toBe("/candidate");
  });

  it("keeps a destination the role can open", () => {
    expect(landingFor("candidate", "/candidate#documents")).toBe("/candidate#documents");
    expect(landingFor("iit_manager", "/manager/preregistrations?dossier=1")).toBe("/manager/preregistrations?dossier=1");
    expect(landingFor("iit_manager", "/programs/abc")).toBe("/programs/abc");
  });

  it("treats the 2I2S and ISA managers like the other school managers", () => {
    for (const role of ["2i2s_manager", "isa_manager"]) {
      expect(landingFor(role, null)).toBe("/manager");
      expect(landingFor(role, "/candidate")).toBe("/manager");
      expect(landingFor(role, "/manager/catalog")).toBe("/manager/catalog");
      expect(landingFor(role, "/manager/equivalence-reports")).toBe("/manager/equivalence-reports");
    }
  });
});
