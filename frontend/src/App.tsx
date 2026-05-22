import { Link, Route, Routes } from 'react-router-dom';
import AckPage from './pages/AckPage';
import CommentPage from './pages/CommentPage';
import UploadPage from './pages/UploadPage';

export default function App() {
  return (
    <Routes>
      <Route path="/upload" element={<UploadPage />} />
      <Route path="/comment" element={<CommentPage />} />
      <Route path="/ack" element={<AckPage />} />
      <Route
        path="*"
        element={
          <nav>
            <p>Open one of:</p>
            <ul>
              <li>
                <Link to="/upload">Upload</Link>
              </li>
              <li>
                <Link to="/comment">Comment</Link>
              </li>
              <li>
                <Link to="/ack">Acknowledge</Link>
              </li>
            </ul>
          </nav>
        }
      />
    </Routes>
  );
}
