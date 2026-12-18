import { Link, Route, Routes } from "react-router-dom";
import { Layout } from "./components/Layout";
import { ChatPage } from "./features/chat/ChatPage";
import { HomePage } from "./features/home/HomePage";
import { LessonPage } from "./features/lessons/LessonPage";
import { LessonsPage } from "./features/lessons/LessonsPage";
import { PracticePage } from "./features/practice/PracticePage";
import { ProgressPage } from "./features/progress/ProgressPage";
import { ReviewPage } from "./features/review/ReviewPage";
import { SettingsPage } from "./features/settings/SettingsPage";

export function App() {
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route index element={<HomePage />} />
        <Route path="practice" element={<PracticePage />} />
        <Route path="sessions/:sessionId" element={<ChatPage />} />
        <Route path="lessons" element={<LessonsPage />} />
        <Route path="lessons/:lessonId" element={<LessonPage />} />
        <Route path="review" element={<ReviewPage />} />
        <Route path="progress" element={<ProgressPage />} />
        <Route path="settings" element={<SettingsPage />} />
        <Route
          path="*"
          element={
            <p>
              Página não encontrada. <Link to="/">Voltar ao início</Link>
            </p>
          }
        />
      </Route>
    </Routes>
  );
}
