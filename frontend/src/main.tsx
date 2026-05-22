import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import { BrowserRouter } from 'react-router-dom';
import App from './App';
import LIFFBootstrap from './liff/LIFFBootstrap';

const rootEl = document.getElementById('root');
if (!rootEl) throw new Error('#root element missing from index.html');

createRoot(rootEl).render(
  <StrictMode>
    <BrowserRouter>
      <LIFFBootstrap>
        <App />
      </LIFFBootstrap>
    </BrowserRouter>
  </StrictMode>,
);
