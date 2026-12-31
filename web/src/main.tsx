import './styles/tokens.css';
import './styles/base.css';
import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import { App } from './App';
import './styles/form.css';
import { wear } from './mine';

createRoot(document.getElementById('root')!).render(<StrictMode><App /></StrictMode>);
wear();
