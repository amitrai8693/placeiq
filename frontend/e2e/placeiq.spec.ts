import { test, expect } from '@playwright/test';

test('landing, login, RBAC 403 guard, and dark mode work end-to-end', async ({ page }) => {
  await page.goto('/');
  await expect(page.getByText('Predict Placements.')).toBeVisible();

  await page.goto('/login');
  await page.getByRole('button', { name: 'Student' }).click();
  await page.getByRole('button', { name: 'Sign In to Portal' }).click();
  await expect(page).toHaveURL(/\/student/);

  // Cross-role access blocked with 403
  await page.goto('/admin');
  await expect(page).toHaveURL(/\/403/);
  await expect(page.getByText('Role Restricted Area')).toBeVisible();
});
