import Markdown from "react-markdown";
import { Link, useParams } from "react-router-dom";
import remarkGfm from "remark-gfm";
import { api } from "../../api/client";
import { Async } from "../../components/Status";
import { LEVEL_LABEL } from "../../lib/format";
import { useAsync } from "../../lib/useAsync";

export function LessonPage() {
  const { lessonId = "" } = useParams();
  const [lesson, reload] = useAsync(() => api.lesson(lessonId), [lessonId]);

  return (
    <Async state={lesson} onRetry={reload}>
      {(l) => (
        <article className="lesson">
          <p className="muted small">
            <Link to="/lessons">← Lições</Link> · {LEVEL_LABEL[l.level]}
          </p>
          <h1>{l.title}</h1>
          <p className="lead">{l.summary}</p>
          <div className="prose">
            <Markdown remarkPlugins={[remarkGfm]}>{l.body}</Markdown>
          </div>
        </article>
      )}
    </Async>
  );
}
