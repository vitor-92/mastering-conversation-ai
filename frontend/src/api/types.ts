// Aliases over the generated OpenAPI types. Never hand-write API shapes:
// regenerate schema.d.ts with `npm run gen:api` after backend changes.
import type { components } from "./schema";

type Schemas = components["schemas"];

export type CEFRLevel = Schemas["CEFRLevel"];
export type Scenario = Schemas["Scenario"];
export type LessonMeta = Schemas["LessonMeta"];
export type Lesson = Schemas["Lesson"];
export type ErrorCategory = Schemas["ErrorCategory"];
export type Message = Schemas["Message"];
export type Correction = Schemas["Correction"];
export type Issue = Schemas["Issue"];
export type Session = Schemas["Session"];
export type SessionDetail = Schemas["SessionDetail"];
export type SessionListItem = Schemas["SessionListItem"];
export type SessionSummary = Schemas["SessionSummary"];
export type ReviewCard = Schemas["ReviewCard"];
export type Grade = Schemas["Grade"];
export type ProgressResponse = Schemas["ProgressResponse"];
export type HealthResponse = Schemas["HealthResponse"];
export type TurnEvent = Schemas["TurnEvent"];
export type SpeechInfo = Schemas["SpeechInfo"];
export type Voice = Schemas["Voice"];
export type TranscriptOut = Schemas["TranscriptOut"];
export type SynthesisRequest = Schemas["SynthesisRequest"];
