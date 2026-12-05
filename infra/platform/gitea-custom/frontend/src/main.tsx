import { StrictMode, type ComponentType } from 'react';
import { createRoot } from 'react-dom/client';
import './styles.css';
import { Landing } from './pages/Landing';
import { AuthAside } from './pages/AuthAside';

// Each Gitea template that wants a React island renders a mount node with data-lj-app.
// Future AI sidebar / agent page register here the same way.
const apps: Record<string, ComponentType> = {
  landing: Landing,
  'auth-aside': AuthAside,
};

document.documentElement.classList.add('lj-react');
for (const node of document.querySelectorAll<HTMLElement>('[data-lj-app]')) {
  const App = apps[node.dataset.ljApp ?? ''];
  if (!App) continue;
  createRoot(node).render(
    <StrictMode>
      <App />
    </StrictMode>,
  );
}
