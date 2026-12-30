import { Component, type ReactNode } from 'react';
import { Button } from './index';

/** A page that broke says so and leaves the rest of the app standing. */
export class Boundary extends Component<{ at: string; children: ReactNode }, { broke: boolean }> {
  override state = { broke: false };
  static getDerivedStateFromError() { return { broke: true }; }
  override componentDidUpdate(was: { at: string }) { if (this.state.broke && was.at !== this.props.at) this.setState({ broke: false }); }
  override render() {
    if (!this.state.broke) return this.props.children;
    return <div className="page"><div className="note bad" role="alert"><strong>This page did not open.</strong> Nothing you saved is lost.<div><Button onClick={() => location.reload()}>Reload</Button></div></div></div>;
  }
}
