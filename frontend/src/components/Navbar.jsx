import React from 'react';
import { useAuth } from '../context/AuthContext';
import Button from './Button';
import { Link } from 'react-router-dom';

function Navbar() {
  const { user, logout } = useAuth();

  return (
    <nav className="bg-indigo-600 p-4 shadow-md">
      <div className="container mx-auto flex justify-between items-center">
        <Link to="/dashboard" className="text-white text-2xl font-bold">
          PayrollApp
        </Link>
        <div className="flex items-center space-x-4">
          {user && (
            <span className="text-white text-lg">
              Welcome, {user.email} ({user.role})
            </span>
          )}
          <Button variant="secondary" onClick={logout} className="ml-4">
            Logout
          </Button>
        </div>
      </div>
    </nav>
  );
}

export default Navbar;