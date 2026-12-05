import { useState } from 'react';
import { describe, it, expect } from 'vitest';
import { render, screen, fireEvent } from '@testing-library/react';
import { Badge, Button, OtpInput, PasswordPolicyInput, StatCard, Table } from '../components/ui';
import { AccessibilityProvider, useAccessibility } from '../context/AccessibilityContext';

const A11yProbe = () => {
  const { settings, toggleTheme, toggleHighContrast, toggleLargeText, toggleReduceMotion } =
    useAccessibility();
  return (
    <div>
      <span data-testid="theme">{settings.theme}</span>
      <span data-testid="hc">{String(settings.highContrast)}</span>
      <span data-testid="lt">{String(settings.largeText)}</span>
      <span data-testid="rm">{String(settings.reduceMotion)}</span>
      <button onClick={toggleTheme}>theme</button>
      <button onClick={toggleHighContrast}>hc</button>
      <button onClick={toggleLargeText}>lt</button>
      <button onClick={toggleReduceMotion}>rm</button>
    </div>
  );
};

describe('PlaceIQ Neo-Brutalist UI Components', () => {
  it('renders Button and fires click handler', () => {
    let clicked = false;
    render(<Button onClick={() => (clicked = true)}>Run Check</Button>);
    const btn = screen.getByRole('button', { name: 'Run Check' });
    fireEvent.click(btn);
    expect(clicked).toBe(true);
  });

  it('renders StatCard and Badge variants cleanly', () => {
    render(
      <div>
        <StatCard label="Placement Rate" value="88%" delta="Live" highlight />
        <Badge variant="accent">Active</Badge>
      </div>
    );
    expect(screen.getByText('Placement Rate')).toBeInTheDocument();
    expect(screen.getByText('88%')).toBeInTheDocument();
    expect(screen.getByText('Active')).toBeInTheDocument();
  });

  it('renders sortable paginated Table', () => {
    const rows = [
      { id: 1, name: 'Zara', cgpa: 8.1 },
      { id: 2, name: 'Aarav', cgpa: 9.2 },
    ];
    render(
      <Table
        data={rows}
        keyExtractor={(r) => r.id}
        columns={[
          { key: 'name', header: 'Name', sortable: true, sortValue: (r) => r.name, render: (r) => r.name },
          { key: 'cgpa', header: 'CGPA', sortable: true, sortValue: (r) => r.cgpa, render: (r) => r.cgpa },
        ]}
      />
    );
    expect(screen.getByText('Zara')).toBeInTheDocument();
    expect(screen.getByText('Aarav')).toBeInTheDocument();
  });

  it('toggles all AccessibilityProvider settings and persists attributes', () => {
    render(
      <AccessibilityProvider>
        <A11yProbe />
      </AccessibilityProvider>
    );
    fireEvent.click(screen.getByText('theme'));
    fireEvent.click(screen.getByText('hc'));
    fireEvent.click(screen.getByText('lt'));
    fireEvent.click(screen.getByText('rm'));
    expect(screen.getByTestId('theme').textContent).toBe('dark');
    expect(screen.getByTestId('hc').textContent).toBe('true');
    expect(screen.getByTestId('lt').textContent).toBe('true');
    expect(screen.getByTestId('rm').textContent).toBe('true');
    expect(document.documentElement.getAttribute('data-theme')).toBe('dark');
  });

  it('supports typing and pasting 6 digits in OtpInput', () => {
    const Harness = () => {
      const [code, setCode] = useState('');
      return (
        <div>
          <OtpInput value={code} onChange={setCode} autoFocus={false} />
          <span data-testid="otp-val">{code}</span>
        </div>
      );
    };
    render(<Harness />);
    const d1 = screen.getByLabelText('Digit 1 of 6');
    fireEvent.paste(d1, { clipboardData: { getData: () => '482910' } });
    expect(screen.getByTestId('otp-val').textContent).toBe('482910');
  });

  it('renders live PasswordPolicyInput checklist and strength meter', () => {
    const PwHarness = () => {
      const [pw, setPw] = useState('Alpha123');
      const [cpw, setCpw] = useState('Alpha123');
      return (
        <PasswordPolicyInput
          password={pw}
          onPasswordChange={setPw}
          confirmPassword={cpw}
          onConfirmPasswordChange={setCpw}
          userEmail="amit@gmail.com"
        />
      );
    };
    render(<PwHarness />);
    expect(screen.getByText('Minimum 8 characters')).toBeInTheDocument();
    expect(screen.getByText('One uppercase letter')).toBeInTheDocument();
    expect(screen.getByText('One lowercase letter')).toBeInTheDocument();
    expect(screen.getByText('One number')).toBeInTheDocument();
    expect(screen.getByText('No spaces')).toBeInTheDocument();
    expect(screen.getByText('Special character (optional)')).toBeInTheDocument();
    expect(screen.getByText('Good')).toBeInTheDocument();

    const input = screen.getByLabelText('Password');
    fireEvent.change(input, { target: { value: 'Alpha123!@' } });
    expect(screen.getByText('Strong')).toBeInTheDocument();
    expect(screen.getByText('Passwords do not match.')).toBeInTheDocument();
  });
});
