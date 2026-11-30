import { useState } from "react";
import { Link, useLocation, useNavigate } from "react-router";

import {
  Eye,
  EyeOff,
  LoaderCircle,
  AlertCircle,
} from "lucide-react";

import { useAuth } from "../../context/AuthContextValue";

export function Login() {
  const { login } = useAuth();

  const navigate = useNavigate();
  const location = useLocation();

  const [form, setForm] = useState({
    email: "",
    password: "",
  });

  const [showPassword, setShowPassword] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [validationErrors, setValidationErrors] = useState({});

  const registeredSuccess = location.state?.registered === true;

  const requestedPath = location.state?.from?.pathname;

  const redirectTo =
    typeof requestedPath === "string" &&
    requestedPath.startsWith("/") &&
    !requestedPath.startsWith("//") &&
    !requestedPath.includes("\\")
      ? requestedPath
      : "/dashboard";

  const isSubmitting = loading;

  const handleChange = (event) => {
    const { name, value } = event.target;

    setForm((previous) => ({
      ...previous,
      [name]: value,
    }));

    setValidationErrors((previous) => ({
      ...previous,
      [name]: "",
    }));

    setError("");
  };

  const validateForm = () => {
    const errors = {};
    const email = form.email.trim();

    if (!email) {
      errors.email = "Email address is required.";
    } else if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) {
      errors.email = "Enter a valid email address.";
    }

    if (!form.password) {
      errors.password = "Password is required.";
    }

    setValidationErrors(errors);

    return Object.keys(errors).length === 0;
  };

  const getErrorMessage = (err) => {
    const data = err?.response?.data;

    if (typeof data?.detail === "string") {
      return data.detail;
    }

    if (typeof data?.message === "string") {
      return data.message;
    }

    if (Array.isArray(data?.non_field_errors)) {
      return data.non_field_errors[0];
    }

    if (typeof err?.message === "string") {
      return err.message;
    }

    return "Unable to sign in. Please try again.";
  };

  const handleSubmit = async (event) => {
    event.preventDefault();

    if (isSubmitting) return;

    setError("");

    if (!validateForm()) return;

    setLoading(true);

    try {
      const result = await login({
        email: form.email.trim().toLowerCase(),
        password: form.password,
      });

      if (result === false || result == null) {
        throw new Error("Invalid email or password.");
      }

      navigate(redirectTo, {
        replace: true,
        state: null,
      });
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen grid grid-cols-1 lg:grid-cols-12 bg-white text-[#141413] antialiased">

      <aside className="lg:col-span-6 bg-[#F7F7F5] border-b border-[#E5E5E3] lg:border-b-0 lg:border-r lg:border-[#E5E5E3] p-6 lg:p-16 flex flex-col justify-center">

        <div className="hidden lg:flex items-center justify-between">

          <span className="font-mono text-xs uppercase tracking-[0.66px] text-[#78716C]">
            MULTI-TENANT PUBLISHING PLATFORM
          </span>

        </div>

        <div className="flex flex-col gap-3 lg:my-auto lg:py-12">

          <Link
            to="/"
            aria-label="Galleonry home"
            className="font-['Newsreader'] text-[28px] leading-[34px] lg:text-[52px] lg:leading-[58px] tracking-[-1.3px] font-normal text-[#141413] hover:text-[#B83A2D] transition-colors duration-150 cursor-pointer"
          >
            Galleonry
          </Link>

          <p className="font-['Inter'] text-sm lg:text-base leading-6 text-[#57534E] max-w-prose">
            Create independent publications, assign clear editorial roles across Authors and Editors, and manage every draft from pitch to public edition. Built for multi-tenant newsrooms running writing and review workflows from first draft to final issue.
          </p>

        </div>

      </aside>

      <main className="lg:col-span-6 bg-white px-6 py-12 lg:p-16 flex flex-col justify-center">

        <div className="w-full mx-auto flex flex-col gap-7 max-w-[400px]">

          <div className="flex items-center border-b border-[#D1D5DB]">

            <Link
              to="/login"
              aria-current="page"
              className="flex-1 text-center pb-3 -mb-px border-b-2 border-[#B83A2D] text-[#18181B] font-['Inter'] text-[15px] font-medium tracking-[0.1px]"
            >
              Sign in
            </Link>

            <Link
              to="/register"
              className="flex-1 text-center pb-3 -mb-px border-b-2 border-transparent text-[#57534E] hover:text-[#18181B] hover:border-[#D1D5DB] font-['Inter'] text-[15px] font-medium tracking-[0.1px] transition-colors duration-150"
            >
              Create account
            </Link>

          </div>

          <div className="flex flex-col gap-5">

            {registeredSuccess && !error && (
              <div
                role="status"
                className="border border-emerald-200 bg-emerald-50 p-3 text-sm text-emerald-700 rounded-sm"
              >
                Account created successfully!
                Please sign in to continue.
              </div>
            )}

            {error && (
              <div
                role="alert"
                aria-live="assertive"
                className="flex items-start gap-3 border border-red-200 bg-red-50 p-3 text-sm text-red-700 rounded-sm"
              >
                <AlertCircle className="w-5 h-5 shrink-0 mt-0.5" />
                <span>{error}</span>
              </div>
            )}

            <form
              onSubmit={handleSubmit}
              noValidate
              className="flex flex-col gap-5"
            >

              <div className="flex flex-col gap-2 w-full">

                <label
                  htmlFor="login-email"
                  className="font-['Inter'] text-sm font-medium text-[#141413]"
                >
                  Email address
                </label>

                <input
                  id="login-email"
                  type="email"
                  name="email"
                  autoComplete="email"
                  inputMode="email"
                  value={form.email}
                  onChange={handleChange}
                  disabled={isSubmitting}
                  required
                  aria-invalid={Boolean(validationErrors.email)}
                  aria-describedby={
                    validationErrors.email
                      ? "login-email-error"
                      : undefined
                  }
                  className={`w-full min-h-[48px] px-3 py-3 font-['Inter'] text-base font-normal bg-white text-[#141413] border rounded-sm outline-none transition-colors focus:border-[#B83A2D] focus:ring-1 focus:ring-[#B83A2D] disabled:bg-[#F7F7F5] ${
                    validationErrors.email
                      ? "border-red-500"
                      : "border-[#D1D5DB]"
                  }`}
                />

                {validationErrors.email && (
                  <p
                    id="login-email-error"
                    className="text-xs text-red-600"
                  >
                    {validationErrors.email}
                  </p>
                )}

              </div>

              <div className="flex flex-col gap-2 w-full">

                <label
                  htmlFor="login-password"
                  className="font-['Inter'] text-sm font-medium text-[#141413]"
                >
                  Password
                </label>

                <div className="relative">

                  <input
                    id="login-password"
                    type={showPassword ? "text" : "password"}
                    name="password"
                    autoComplete="current-password"
                    value={form.password}
                    onChange={handleChange}
                    disabled={isSubmitting}
                    required
                    aria-invalid={Boolean(validationErrors.password)}
                    aria-describedby={
                      validationErrors.password
                        ? "login-password-error"
                        : undefined
                    }
                    className={`w-full min-h-[48px] px-3 py-3 pr-12 font-['Inter'] text-base font-normal bg-white text-[#141413] border rounded-sm outline-none transition-colors focus:border-[#B83A2D] focus:ring-1 focus:ring-[#B83A2D] disabled:bg-[#F7F7F5] ${
                      validationErrors.password
                        ? "border-red-500"
                        : "border-[#D1D5DB]"
                    }`}
                  />

                  <button
                    type="button"
                    onClick={() =>
                      setShowPassword((previous) => !previous)
                    }
                    disabled={isSubmitting}
                    aria-label={
                      showPassword
                        ? "Hide password"
                        : "Show password"
                    }
                    aria-pressed={showPassword}
                    className="absolute right-3 top-1/2 -translate-y-1/2 text-[#57534E] hover:text-[#141413] transition-colors disabled:opacity-50"
                  >
                    {showPassword ? (
                      <EyeOff
                        className="w-5 h-5"
                        aria-hidden="true"
                      />
                    ) : (
                      <Eye
                        className="w-5 h-5"
                        aria-hidden="true"
                      />
                    )}
                  </button>

                </div>

                {validationErrors.password && (
                  <p
                    id="login-password-error"
                    className="text-xs text-red-600"
                  >
                    {validationErrors.password}
                  </p>
                )}

              </div>

              <button
                type="submit"
                disabled={isSubmitting}
                className="w-full min-h-[48px] inline-flex items-center justify-center gap-2 bg-[#141413] text-white hover:bg-[#B83A2D] font-['Inter'] text-base font-medium tracking-[0.1px] px-4 py-3 rounded-sm border border-[#141413] hover:border-[#B83A2D] transition-colors duration-150 focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-[#B83A2D] disabled:cursor-not-allowed disabled:opacity-60"
              >

                {isSubmitting ? (
                  <>
                    <LoaderCircle className="w-5 h-5 animate-spin" />
                    Signing in...
                  </>
                ) : (
                  "Sign in"
                )}

              </button>

            </form>

          </div>

        </div>

      </main>

    </div>
  );
}

export default Login;
