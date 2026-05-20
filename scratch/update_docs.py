import os
import re

filepath = r"d:\Projects\Panchayat-housing-society-main\Panchayat-housing-society-main\panchayat_documentation.html"

with open(filepath, "r", encoding="utf-8") as f:
    content = f.read()

# Let's perform high-level string replacements

# 1. Update the sidebar navigation to include Visitors link under Features section
old_sidebar_features = """            <div class="sidebar-section-title">Features</div>
            <a href="#authentication"><i class="fas fa-lock"></i> Authentication</a>
            <a href="#society-workflow"><i class="fas fa-user-shield"></i> Society Setup</a>
            <a href="#complaints"><i class="fas fa-ticket-alt"></i> Complaints</a>
            <a href="#bylaws"><i class="fas fa-gavel"></i> Bylaw Bot</a>
            <a href="#services"><i class="fas fa-tools"></i> Services</a>
            <a href="#finance"><i class="fas fa-money-bill-wave"></i> Finance</a>
            <a href="#notices"><i class="fas fa-bullhorn"></i> Notices</a>
            <a href="#admin"><i class="fas fa-user-shield"></i> Admin Panel</a>"""

new_sidebar_features = """            <div class="sidebar-section-title">Features</div>
            <a href="#authentication"><i class="fas fa-lock"></i> Authentication</a>
            <a href="#society-workflow"><i class="fas fa-user-shield"></i> Society Setup</a>
            <a href="#complaints"><i class="fas fa-ticket-alt"></i> Complaints</a>
            <a href="#bylaws"><i class="fas fa-gavel"></i> Bylaw Bot</a>
            <a href="#services"><i class="fas fa-tools"></i> Services</a>
            <a href="#visitors"><i class="fas fa-users-viewfinder"></i> Visitors</a>
            <a href="#finance"><i class="fas fa-money-bill-wave"></i> Finance</a>
            <a href="#notices"><i class="fas fa-bullhorn"></i> Notices</a>
            <a href="#admin"><i class="fas fa-user-shield"></i> Admin Panel</a>"""

content = content.replace(old_sidebar_features, new_sidebar_features)

# 2. Update the "Roles" section to add the Guard role card and expand the Permission Matrix
old_roles_section = """                <h3>Three User Roles</h3>
                
                <div class="card">
                    <div class="card-header">
                        <span class="badge badge-admin me-2">Admin</span> Super User (Society Admin)
                    </div>
                    <div class="card-body">
                        <p>Full system access across all societies. Can manage societies, users, roles, bylaws, services, and view audit logs.</p>
                        <p class="mb-0"><strong>Access URL:</strong> <code>/admin-panel/</code></p>
                    </div>
                </div>
                
                <div class="card">
                    <div class="card-header">
                        <span class="badge badge-committee me-2">Committee</span> Committee Member (Secretary/Treasurer)
                    </div>
                    <div class="card-body">
                        <p>Society-level access. Manage complaints, post notices, track dues, and view service bookings.</p>
                        <p class="mb-0"><strong>Access URL:</strong> <code>/committee/</code></p>
                    </div>
                </div>
                
                <div class="card">
                    <div class="card-header">
                        <span class="badge badge-resident me-2">Resident</span> Flat Owner/Tenant
                    </div>
                    <div class="card-body">
                        <p>Personal access only. Submit complaints, book services, view dues, and read notices.</p>
                        <p class="mb-0"><strong>Access URL:</strong> <code>/resident/</code></p>
                    </div>
                </div>
                
                <h3>Permission Matrix</h3>
                <table class="table table-bordered table-striped">
                    <thead>
                        <tr>
                            <th>Feature</th>
                            <th>Admin</th>
                            <th>Committee</th>
                            <th>Resident</th>
                        </tr>
                    </thead>
                    <tbody>
                        <tr><td>Login to system</td><td><span class="badge badge-yes">YES</span></td><td><span class="badge badge-yes">YES</span></td><td><span class="badge badge-yes">YES</span></td></tr>
                        <tr><td>View all complaints</td><td><span class="badge badge-yes">YES</span></td><td><span class="badge badge-yes">YES</span></td><td><span class="badge badge-own">OWN ONLY</span></td></tr>
                        <tr><td>Submit complaint</td><td><span class="badge badge-no">NO</span></td><td><span class="badge badge-no">NO</span></td><td><span class="badge badge-yes">YES</span></td></tr>
                        <tr><td>Edit complaint</td><td><span class="badge badge-no">NO</span></td><td><span class="badge badge-yes">YES</span></td><td><span class="badge badge-own">OWN ONLY</span></td></tr>
                        <tr><td>Delete complaint</td><td><span class="badge badge-no">NO</span></td><td><span class="badge badge-yes">YES</span></td><td><span class="badge badge-own">OWN ONLY (Open)</span></td></tr>
                        <tr><td>Resolve complaint</td><td><span class="badge badge-no">NO</span></td><td><span class="badge badge-yes">YES</span></td><td><span class="badge badge-no">NO</span></td></tr>
                        <tr><td>Upload bylaw PDF</td><td><span class="badge badge-yes">YES</span></td><td><span class="badge badge-no">NO</span></td><td><span class="badge badge-no">NO</span></td></tr>
                        <tr><td>Ask bylaw bot</td><td><span class="badge badge-yes">YES</span></td><td><span class="badge badge-yes">YES</span></td><td><span class="badge badge-yes">YES</span></td></tr>
                        <tr><td>Book services</td><td><span class="badge badge-no">NO</span></td><td><span class="badge badge-no">NO</span></td><td><span class="badge badge-yes">YES</span></td></tr>
                        <tr><td>Manage services</td><td><span class="badge badge-yes">YES</span></td><td><span class="badge badge-no">NO</span></td><td><span class="badge badge-no">NO</span></td></tr>
                        <tr><td>View service bookings</td><td><span class="badge badge-yes">YES</span></td><td><span class="badge badge-yes">YES</span></td><td><span class="badge badge-own">OWN ONLY</span></td></tr>
                        <tr><td>Enter maintenance</td><td><span class="badge badge-no">NO</span></td><td><span class="badge badge-yes">YES</span></td><td><span class="badge badge-no">NO</span></td></tr>
                        <tr><td>View dues</td><td><span class="badge badge-yes">YES</span></td><td><span class="badge badge-yes">YES</span></td><td><span class="badge badge-own">OWN ONLY</span></td></tr>
                        <tr><td>Mark dues paid</td><td><span class="badge badge-no">NO</span></td><td><span class="badge badge-yes">YES</span></td><td><span class="badge badge-no">NO</span></td></tr>
                        <tr><td>Post notices</td><td><span class="badge badge-yes">YES</span></td><td><span class="badge badge-yes">YES</span></td><td><span class="badge badge-no">NO</span></td></tr>
                        <tr><td>View notices</td><td><span class="badge badge-yes">YES</span></td><td><span class="badge badge-yes">YES</span></td><td><span class="badge badge-yes">YES</span></td></tr>
                        <tr><td>View AI summary</td><td><span class="badge badge-yes">YES</span></td><td><span class="badge badge-yes">YES</span></td><td><span class="badge badge-no">NO</span></td></tr>
                        <tr><td>Approve users</td><td><span class="badge badge-yes">YES</span></td><td><span class="badge badge-yes">YES</span></td><td><span class="badge badge-no">NO</span></td></tr>
                        <tr><td>View audit logs</td><td><span class="badge badge-yes">YES</span></td><td><span class="badge badge-no">NO</span></td><td><span class="badge badge-no">NO</span></td></tr>
                    </tbody>
                </table>"""

new_roles_section = """                <h3>Four User Roles</h3>
                
                <div class="card">
                    <div class="card-header">
                        <span class="badge badge-admin me-2">Admin</span> Super User (Society Admin)
                    </div>
                    <div class="card-body">
                        <p>Full system access across all societies. Can manage societies, users, roles, bylaws, services, and view audit logs.</p>
                        <p class="mb-0"><strong>Access URL:</strong> <code>/admin-panel/</code></p>
                    </div>
                </div>
                
                <div class="card">
                    <div class="card-header">
                        <span class="badge badge-committee me-2">Committee</span> Committee Member (Secretary/Treasurer)
                    </div>
                    <div class="card-body">
                        <p>Society-level access. Manage complaints, post notices, track dues, view service bookings, and manage security guards.</p>
                        <p class="mb-0"><strong>Access URL:</strong> <code>/committee/</code></p>
                    </div>
                </div>
                
                <div class="card">
                    <div class="card-header">
                        <span class="badge badge-resident me-2">Resident</span> Flat Owner/Tenant
                    </div>
                    <div class="card-body">
                        <p>Personal access only. Submit complaints, book services, view dues, read notices, and pre-approve visitors.</p>
                        <p class="mb-0"><strong>Access URL:</strong> <code>/resident/</code></p>
                    </div>
                </div>

                <div class="card">
                    <div class="card-header">
                        <span class="badge badge-guard me-2" style="background: linear-gradient(135deg, #E0F2FE 0%, #BAE6FD 100%); color: #0369A1;">Guard</span> Security Guard
                    </div>
                    <div class="card-body">
                        <p>Gate-level access. Register visitor entries, verify pre-approved passcodes, view pending resident approvals, manage active inside visitors, and review logs.</p>
                        <p class="mb-0"><strong>Access URL:</strong> <code>/security-panel/</code></p>
                    </div>
                </div>
                
                <h3>Permission Matrix</h3>
                <table class="table table-bordered table-striped">
                    <thead>
                        <tr>
                            <th>Feature</th>
                            <th>Admin</th>
                            <th>Committee</th>
                            <th>Resident</th>
                            <th>Guard</th>
                        </tr>
                    </thead>
                    <tbody>
                        <tr><td>Login to system</td><td><span class="badge badge-yes">YES</span></td><td><span class="badge badge-yes">YES</span></td><td><span class="badge badge-yes">YES</span></td><td><span class="badge badge-yes">YES</span></td></tr>
                        <tr><td>View all complaints</td><td><span class="badge badge-yes">YES</span></td><td><span class="badge badge-yes">YES</span></td><td><span class="badge badge-own">OWN ONLY</span></td><td><span class="badge badge-no">NO</span></td></tr>
                        <tr><td>Submit complaint</td><td><span class="badge badge-no">NO</span></td><td><span class="badge badge-no">NO</span></td><td><span class="badge badge-yes">YES</span></td><td><span class="badge badge-no">NO</span></td></tr>
                        <tr><td>Edit complaint</td><td><span class="badge badge-no">NO</span></td><td><span class="badge badge-yes">YES</span></td><td><span class="badge badge-own">OWN ONLY</span></td><td><span class="badge badge-no">NO</span></td></tr>
                        <tr><td>Delete complaint</td><td><span class="badge badge-no">NO</span></td><td><span class="badge badge-yes">YES</span></td><td><span class="badge badge-own">OWN ONLY (Open)</span></td><td><span class="badge badge-no">NO</span></td></tr>
                        <tr><td>Resolve complaint</td><td><span class="badge badge-no">NO</span></td><td><span class="badge badge-yes">YES</span></td><td><span class="badge badge-no">NO</span></td><td><span class="badge badge-no">NO</span></td></tr>
                        <tr><td>Upload bylaw PDF</td><td><span class="badge badge-yes">YES</span></td><td><span class="badge badge-no">NO</span></td><td><span class="badge badge-no">NO</span></td><td><span class="badge badge-no">NO</span></td></tr>
                        <tr><td>Ask bylaw bot</td><td><span class="badge badge-yes">YES</span></td><td><span class="badge badge-yes">YES</span></td><td><span class="badge badge-yes">YES</span></td><td><span class="badge badge-no">NO</span></td></tr>
                        <tr><td>Book services</td><td><span class="badge badge-no">NO</span></td><td><span class="badge badge-no">NO</span></td><td><span class="badge badge-yes">YES</span></td><td><span class="badge badge-no">NO</span></td></tr>
                        <tr><td>Manage services</td><td><span class="badge badge-yes">YES</span></td><td><span class="badge badge-no">NO</span></td><td><span class="badge badge-no">NO</span></td><td><span class="badge badge-no">NO</span></td></tr>
                        <tr><td>View service bookings</td><td><span class="badge badge-yes">YES</span></td><td><span class="badge badge-yes">YES</span></td><td><span class="badge badge-own">OWN ONLY</span></td><td><span class="badge badge-no">NO</span></td></tr>
                        <tr><td>Enter maintenance</td><td><span class="badge badge-no">NO</span></td><td><span class="badge badge-yes">YES</span></td><td><span class="badge badge-no">NO</span></td><td><span class="badge badge-no">NO</span></td></tr>
                        <tr><td>View dues</td><td><span class="badge badge-yes">YES</span></td><td><span class="badge badge-yes">YES</span></td><td><span class="badge badge-own">OWN ONLY</span></td><td><span class="badge badge-no">NO</span></td></tr>
                        <tr><td>Mark dues paid</td><td><span class="badge badge-no">NO</span></td><td><span class="badge badge-yes">YES</span></td><td><span class="badge badge-no">NO</span></td><td><span class="badge badge-no">NO</span></td></tr>
                        <tr><td>Post notices</td><td><span class="badge badge-yes">YES</span></td><td><span class="badge badge-yes">YES</span></td><td><span class="badge badge-no">NO</span></td><td><span class="badge badge-no">NO</span></td></tr>
                        <tr><td>View notices</td><td><span class="badge badge-yes">YES</span></td><td><span class="badge badge-yes">YES</span></td><td><span class="badge badge-yes">YES</span></td><td><span class="badge badge-no">NO</span></td></tr>
                        <tr><td>View AI summary</td><td><span class="badge badge-yes">YES</span></td><td><span class="badge badge-yes">YES</span></td><td><span class="badge badge-no">NO</span></td><td><span class="badge badge-no">NO</span></td></tr>
                        <tr><td>Approve users</td><td><span class="badge badge-yes">YES</span></td><td><span class="badge badge-yes">YES</span></td><td><span class="badge badge-no">NO</span></td><td><span class="badge badge-no">NO</span></td></tr>
                        <tr><td>View audit logs</td><td><span class="badge badge-yes">YES</span></td><td><span class="badge badge-yes">YES</span></td><td><span class="badge badge-no">NO</span></td><td><span class="badge badge-no">NO</span></td></tr>
                        <!-- New visitor rows -->
                        <tr><td>Pre-approve guests</td><td><span class="badge badge-no">NO</span></td><td><span class="badge badge-no">NO</span></td><td><span class="badge badge-yes">YES</span></td><td><span class="badge badge-no">NO</span></td></tr>
                        <tr><td>Verify passcode</td><td><span class="badge badge-no">NO</span></td><td><span class="badge badge-no">NO</span></td><td><span class="badge badge-no">NO</span></td><td><span class="badge badge-yes">YES</span></td></tr>
                        <tr><td>Register gate entry</td><td><span class="badge badge-no">NO</span></td><td><span class="badge badge-no">NO</span></td><td><span class="badge badge-no">NO</span></td><td><span class="badge badge-yes">YES</span></td></tr>
                        <tr><td>Approve ad-hoc visitor</td><td><span class="badge badge-no">NO</span></td><td><span class="badge badge-no">NO</span></td><td><span class="badge badge-own">OWN ONLY</span></td><td><span class="badge badge-no">NO</span></td></tr>
                        <tr><td>Visitor exit checkout</td><td><span class="badge badge-no">NO</span></td><td><span class="badge badge-no">NO</span></td><td><span class="badge badge-no">NO</span></td><td><span class="badge badge-yes">YES</span></td></tr>
                        <tr><td>Prune/export logs</td><td><span class="badge badge-no">NO</span></td><td><span class="badge badge-yes">YES</span></td><td><span class="badge badge-no">NO</span></td><td><span class="badge badge-yes">YES</span></td></tr>
                        <tr><td>Manage guard accounts</td><td><span class="badge badge-yes">YES</span></td><td><span class="badge badge-yes">YES</span></td><td><span class="badge badge-no">NO</span></td><td><span class="badge badge-no">NO</span></td></tr>
                    </tbody>
                </table>"""

content = content.replace(old_roles_section, new_roles_section)

# 3. Update the "Services" section to document the interactive booking calendar
old_services_section = """            <section id="services">
                <div class="section-header">
                    <h2><i class="fas fa-tools me-2"></i>6. Service Booking System</h2>
                </div>
                
                <h3>6.1 Available Services</h3>
                <p>Default services seeded in the system:</p>
                <ul>
                    <li>Plumber - Fix taps, pipes, drainage</li>
                    <li>Electrician - Wiring, switches, MCB</li>
                    <li>Laundry - Pickup and delivery</li>
                    <li>Carpenter - Furniture and fixtures</li>
                </ul>
                
                <h3>6.2 How to Book (Resident)</h3>
                <ol class="step-list">
                    <li>Go to Services tab</li>
                    <li>See service cards with vendor name and price</li>
                    <li>Click "Book" on desired service</li>
                    <li>Select date from date picker</li>
                    <li>Available time slots load as radio buttons</li>
                    <li>Select slot and click Confirm</li>
                    <li>Booking confirmed with ID</li>
                    <li>Slot marked unavailable for others</li>
                </ol>
                
                <h3>6.3 Cancel Booking</h3>
                <p>My Bookings section shows all bookings. Cancel available if more than 2 hours before slot. On cancel, slot becomes available again.</p>
                
                <h3>6.4 Admin Manages Services</h3>
                <p>Admin can add new services with vendor details, set price per slot, generate slots in bulk, and activate/deactivate services.</p>
            </section>"""

new_services_section = """            <section id="services">
                <div class="section-header">
                    <h2><i class="fas fa-tools me-2"></i>6. Service Booking System</h2>
                </div>
                
                <h3>6.1 Available Services</h3>
                <p>Default services seeded in the system:</p>
                <ul>
                    <li>Plumber - Fix taps, pipes, drainage</li>
                    <li>Electrician - Wiring, switches, MCB</li>
                    <li>Laundry - Pickup and delivery</li>
                    <li>Carpenter - Furniture and fixtures</li>
                </ul>
                
                <h3>6.2 Interactive Booking Calendar UI (Resident)</h3>
                <p>The service booking system uses an interactive calendar scheduler to manage service vendor availability:</p>
                <ol class="step-list">
                    <li>Go to the **Services** tab in the Resident Dashboard.</li>
                    <li>View available services with rates and vendor names. Click **Book Service**.</li>
                    <li>An interactive calendar scheduler opens. Select the desired date.</li>
                    <li>The system dynamically retrieves the generated slots for that date and displays their availability status.</li>
                    <li>Select an open time slot and click **Confirm Booking**.</li>
                    <li>Once booked:
                        <ul>
                            <li>The booking is registered in the database.</li>
                            <li>The slot's availability is set to false, instantly blocking it from other residents.</li>
                            <li>The service request appears under **My Bookings**.</li>
                        </ul>
                    </li>
                </ol>
                
                <h3>6.3 Booking Cancellations</h3>
                <p>Residents can view their scheduled bookings under **My Bookings**. 
                Cancellations are allowed up to 2 hours before the appointment. Upon cancellation, the booked slot is instantly marked as available again, allowing other residents to book it.</p>
                
                <h3>6.4 Slot Generation & Vendor Management (Admin)</h3>
                <p>Admin users can add new services, set pricing, define vendors, and generate time slots in bulk for any service type.</p>
            </section>

            <!-- SECTION 6B: VISITOR MANAGEMENT -->
            <section id="visitors">
                <div class="section-header">
                    <h2><i class="fas fa-users-viewfinder me-2"></i>6B. Visitor Management System</h2>
                </div>
                
                <h3>Multi-Society Isolation</h3>
                <p>Panchayat features strict security boundaries to prevent cross-society data leakage. Visitor records, guard roles, and dashboard panels are strictly partitioned by society. Guards and residents of Society A can never access records or log data for Society B.</p>
                
                <h3>Three Visitor Workflows</h3>
                
                <div class="row">
                    <div class="col-md-6 mb-4">
                        <div class="card h-100">
                            <div class="card-header"><i class="fas fa-user-check me-2"></i>1. Resident Pre-Approval</div>
                            <div class="card-body">
                                <p>Residents can pre-approve guests in advance to bypass long manual registration at the gate:</p>
                                <ol class="small">
                                    <li>Resident logs into the dashboard, navigates to the **Visitor Pre-Approval** widget.</li>
                                    <li>Enters the guest's name, phone, purpose, date, and submits.</li>
                                    <li>The system generates a unique **6-digit passcode** (valid only for that day).</li>
                                    <li>The resident shares this code with the guest.</li>
                                    <li>At the gate, the visitor gives the passcode to the guard.</li>
                                    <li>The guard enters the code into the **Verify Passcode** tab on their dashboard.</li>
                                    <li>Upon verification, the visitor is checked in immediately.</li>
                                </ol>
                            </div>
                        </div>
                    </div>
                    <div class="col-md-6 mb-4">
                        <div class="card h-100">
                            <div class="card-header"><i class="fas fa-id-card me-2"></i>2. Ad-hoc Gate Entries</div>
                            <div class="card-body">
                                <p>For unplanned visitors, delivery executives, or vendors:</p>
                                <ol class="small">
                                    <li>The Security Guard registers the visitor by entering their name, phone, wing, flat number, and purpose in the **New Entry** tab.</li>
                                    <li>The entry status is initially set to <code>Pending Approval</code>.</li>
                                    <li>The host resident instantly sees the request under **Pending Approvals** on their resident dashboard.</li>
                                    <li>The resident reviews details and clicks **Approve** or **Deny**.</li>
                                    <li>The guard receives the live decision on the Security dashboard under **Pending Approvals**.</li>
                                    <li>If approved, the guard clicks **Check-In** to let them inside. If denied, the entry is canceled.</li>
                                </ol>
                            </div>
                        </div>
                    </div>
                </div>

                <h3>Guard Management (Committee Control)</h3>
                <p>To prevent security breaches, only the society committee members (Secretary and Treasurer) can manage guard personnel:</p>
                <ul>
                    <li>Committee members can view guards currently active for their society.</li>
                    <li>They can register new guard accounts (providing username, name, phone, and password).</li>
                    <li>Guards are auto-assigned to the committee's society.</li>
                    <li>Committee members can permanently delete/revoke guard access at any time.</li>
                </ul>

                <h3>History, Pruning & Data Export</h3>
                <ul>
                    <li><strong>Historical Logs</strong>: Both guards and committee members can view visitor history logs.</li>
                    <li><strong>Filtering & Search</strong>: Logs are filterable by visitor name, specific date, and month.</li>
                    <li><strong>Pruning (Delete Old Logs)</strong>: Authorized users can prune visitor records older than 30 days.</li>
                    <li><strong>Secure CSV Export</strong>: Exports visitor logs for any specific date into a CSV spreadsheet. Downloads are initiated via secure AJAX token handling to avoid exposure of credentials in standard links.</li>
                </ul>
            </section>"""

content = content.replace(old_services_section, new_services_section)

# 4. Add the Visitor APIs to the API Reference section
old_finance_api = """                        <tr>
                            <td><code>/api/finance/dues/&lt;id&gt;/mark-paid/</code></td>
                            <td><span class="method-badge method-put">PUT</span></td>
                            <td>Mark dues as paid</td>
                        </tr>
                    </tbody>
                </table>
                
                <h3>Notice APIs</h3>"""

new_finance_api = """                        <tr>
                            <td><code>/api/finance/dues/&lt;id&gt;/mark-paid/</code></td>
                            <td><span class="method-badge method-put">PUT</span></td>
                            <td>Mark dues as paid</td>
                        </tr>
                    </tbody>
                </table>

                <h3>Visitor & Guard APIs</h3>
                <table class="table table-bordered">
                    <thead>
                        <tr>
                            <th>Endpoint</th>
                            <th>Method</th>
                            <th>Description</th>
                        </tr>
                    </thead>
                    <tbody>
                        <tr>
                            <td><code>/api/visitors/</code></td>
                            <td><span class="method-badge method-get">GET</span></td>
                            <td>List visitor logs (supports <code>name</code>, <code>date</code>, <code>month</code> query params)</td>
                        </tr>
                        <tr>
                            <td><code>/api/visitors/</code></td>
                            <td><span class="method-badge method-post">POST</span></td>
                            <td>Create a visitor entry (Ad-hoc by Guard / Pre-approved by Resident)</td>
                        </tr>
                        <tr>
                            <td><code>/api/visitors/&lt;id&gt;/approve/</code></td>
                            <td><span class="method-badge method-post">POST</span></td>
                            <td>Approve or deny visitor entry (Resident)</td>
                        </tr>
                        <tr>
                            <td><code>/api/visitors/&lt;id&gt;/check-in/</code></td>
                            <td><span class="method-badge method-post">POST</span></td>
                            <td>Check-in approved visitor (Guard)</td>
                        </tr>
                        <tr>
                            <td><code>/api/visitors/&lt;id&gt;/check-out/</code></td>
                            <td><span class="method-badge method-post">POST</span></td>
                            <td>Check-out visitor exiting the gate (Guard)</td>
                        </tr>
                        <tr>
                            <td><code>/api/visitors/verify-passcode/</code></td>
                            <td><span class="method-badge method-post">POST</span></td>
                            <td>Verify 6-digit pre-approval passcode (Guard)</td>
                        </tr>
                        <tr>
                            <td><code>/api/visitors/delete-old/</code></td>
                            <td><span class="method-badge method-delete">DELETE</span></td>
                            <td>Delete visitor logs older than 30 days (Guard/Committee)</td>
                        </tr>
                        <tr>
                            <td><code>/api/visitors/export/</code></td>
                            <td><span class="method-badge method-get">GET</span></td>
                            <td>Export visitor logs for a specific <code>date</code> to CSV</td>
                        </tr>
                        <tr>
                            <td><code>/api/visitors/guards/</code></td>
                            <td><span class="method-badge method-get">GET</span></td>
                            <td>List all security guards in the society (Committee)</td>
                        </tr>
                        <tr>
                            <td><code>/api/visitors/guards/</code></td>
                            <td><span class="method-badge method-post">POST</span></td>
                            <td>Add a new security guard to the society (Committee)</td>
                        </tr>
                        <tr>
                            <td><code>/api/visitors/guards/&lt;id&gt;/</code></td>
                            <td><span class="method-badge method-delete">DELETE</span></td>
                            <td>Remove a security guard account (Committee)</td>
                        </tr>
                    </tbody>
                </table>
                
                <h3>Notice APIs</h3>"""

content = content.replace(old_finance_api, new_finance_api)

# 5. Add the visitors table to the database schema reference
old_db_schema = """                <div class="callout callout-info">
                    <div class="callout-title"><i class="fas fa-info-circle"></i> Additional Tables</div>
                    <div>Other tables include: bylaws, services, service_slots, bookings, maintenance_categories, maintenance_ledger, dues, notices, audit_logs, complaint_notes</div>
                </div>"""

new_db_schema = """                <h4>visitors</h4>
                <table class="table table-bordered table-striped">
                    <thead><tr><th>Column</th><th>Type</th><th>Constraints</th><th>Description</th></tr></thead>
                    <tbody>
                        <tr><td>id</td><td>BIGINT</td><td>PK, AUTO_INCREMENT</td><td>Primary key</td></tr>
                        <tr><td>society_id</td><td>BIGINT</td><td>FK → societies.id</td><td>Society partitioning reference</td></tr>
                        <tr><td>name</td><td>VARCHAR(100)</td><td>NOT NULL</td><td>Visitor's name</td></tr>
                        <tr><td>phone</td><td>VARCHAR(15)</td><td>NOT NULL</td><td>Visitor's contact number</td></tr>
                        <tr><td>wing</td><td>VARCHAR(10)</td><td>NOT NULL</td><td>Target building block/wing</td></tr>
                        <tr><td>flat_no</td><td>VARCHAR(20)</td><td>NOT NULL</td><td>Target flat number</td></tr>
                        <tr><td>purpose</td><td>VARCHAR(255)</td><td>NOT NULL</td><td>Reason for visiting</td></tr>
                        <tr><td>status</td><td>VARCHAR(20)</td><td>DEFAULT 'pending'</td><td>pending/approved/denied/entered/exited</td></tr>
                        <tr><td>resident_id</td><td>BIGINT</td><td>FK → users.id</td><td>Host resident being visited</td></tr>
                        <tr><td>created_by_id</td><td>BIGINT</td><td>FK → users.id</td><td>Creator of the log (guard or resident)</td></tr>
                        <tr><td>entry_time</td><td>DATETIME</td><td>NULL</td><td>Check-in timestamp</td></tr>
                        <tr><td>exit_time</td><td>DATETIME</td><td>NULL</td><td>Check-out timestamp</td></tr>
                        <tr><td>passcode</td><td>VARCHAR(6)</td><td>NULL</td><td>6-digit pre-approval code</td></tr>
                        <tr><td>is_pre_approved</td><td>BOOLEAN</td><td>DEFAULT FALSE</td><td>Pre-approved flag</td></tr>
                        <tr><td>created_at</td><td>DATETIME</td><td>NOT NULL</td><td>Log creation time</td></tr>
                        <tr><td>updated_at</td><td>DATETIME</td><td>NOT NULL</td><td>Last update time</td></tr>
                    </tbody>
                </table>

                <div class="callout callout-info">
                    <div class="callout-title"><i class="fas fa-info-circle"></i> Additional Tables</div>
                    <div>Other tables include: bylaws, services, service_slots, bookings, maintenance_categories, maintenance_ledger, dues, notices, audit_logs, complaint_notes</div>
                </div>"""

content = content.replace(old_db_schema, new_db_schema)

# 6. Resolve the duplicate Installation section, conflict markers and clean up the thousands of blank lines.
# Let's find Section 6: Installation and clean it.
# We will match from <!-- SECTION 6: INSTALLATION --> to Quick Start Credentials
# Let's look at the markers. We have a section ending with </section> then some conflict markers, and blank lines, then prerequisites, etc.
# Let's replace the whole section starting from <!-- SECTION 6: INSTALLATION --> to <!-- SECTION 7: CREDENTIALS -->

clean_installation_section = """            <!-- SECTION 6: INSTALLATION -->
            <section id="installation">
                <div class="section-header">
                    <h2><i class="fas fa-download me-2"></i>12. How to Install</h2>
                </div>

                <p>This installation guide works for both users who clone the repository and users who download the ZIP file from GitHub.</p>
                <h3>Working with the ZIP file</h3>
                <p>If you downloaded the ZIP from GitHub, unzip it first and then open the project folder in your terminal.</p>
                <pre>cd Panchayat-housing-society-main</pre>

                <h3>Prerequisites</h3>
                <ul>
                    <li>Python 3.11+ → <a href="https://www.python.org/downloads">python.org/downloads</a></li>
                    <li>MySQL 8.0+ → <a href="https://dev.mysql.com/downloads/mysql">dev.mysql.com</a></li>
                    <li>Git (optional) → <a href="https://git-scm.com">git-scm.com</a></li>
                </ul>

                <h3>Step 1: Open the project folder / clone</h3>
                <pre>git clone https://github.com/Vikash97600/Panchayat-housing-society.git
cd Panchayat-housing-society-main</pre>

                <h3>Step 2: Create a virtual environment</h3>
                <pre>python -m venv venv

# Windows
venv\\Scripts\\activate

# Mac/Linux
source venv/bin/activate</pre>

                <h3>Step 3: Install dependencies</h3>
                <pre>pip install -r requirements.txt</pre>
                <p><strong>Important:</strong> This project includes <code>PyMySQL</code> in <code>requirements.txt</code> so MySQL compatibility works without requiring <code>mysqlclient</code> compilation on Windows.</p>

                <h3>Step 4: Create the MySQL database</h3>
                <pre>CREATE DATABASE panchayat_db 
  CHARACTER SET utf8mb4 
  COLLATE utf8mb4_unicode_ci;</pre>

                <h3>Step 5: Create the <code>.env</code> file</h3>
                <pre>SECRET_KEY=your-django-secret-key
DEBUG=True
DB_NAME=panchayat_db
DB_USER=root
DB_PASSWORD=root
DB_HOST=localhost
DB_PORT=3306
GEMINI_API_KEY=your-gemini-api-key
GROQ_API_KEY=your-groq-api-key</pre>

                <div class="callout callout-info">
                    <div class="callout-title"><i class="fas fa-key"></i> API Keys</div>
                    <div><strong>Gemini:</strong> <a href="https://aistudio.google.com">aistudio.google.com</a></div>
                    <div><strong>Groq:</strong> <a href="https://console.groq.com">console.groq.com</a></div>
                </div>

                <h3>Step 6: Run migrations</h3>
                <pre>python manage.py migrate</pre>

                <h3>Step 7: Seed sample data</h3>
                <pre>python manage.py seed_panchayat</pre>

                <h3>Step 8: Run the server</h3>
                <pre>python manage.py runserver

# If port 8000 is already in use:
python manage.py runserver 8001</pre>
            </section>
            
            <!-- SECTION 7: CREDENTIALS -->"""

# We find the installation block. Let's find the start point and the end point.
install_start = content.find("<!-- SECTION 6: INSTALLATION -->")
credentials_start = content.find("<!-- SECTION 7: CREDENTIALS -->")

if install_start != -1 and credentials_start != -1:
    content = content[:install_start] + clean_installation_section + content[credentials_start + len("<!-- SECTION 7: CREDENTIALS -->"):]
    print("Cleaned up Installation block!")
else:
    print("Could not find start/end markers for installation block!")

# 7. Clean up the other conflict marker in the Troubleshooting section
conflict_str = """<<<<<<< HEAD
=======
                            <li>Install the repository requirements first: <code>pip install -r requirements.txt</code>.</li>
                            <li>The project now uses <code>PyMySQL</code> for MySQL compatibility on Windows.</li>
                            <li>If you intentionally want <code>mysqlclient</code> instead, install the platform-specific dependencies first and then run <code>pip install mysqlclient</code>.</li>
=======
                            <li>Install the repository requirements first: <code>pip install -r requirements.txt</code>.</li>
                            <li>The project now uses <code>PyMySQL</code> for MySQL compatibility on Windows.</li>
                            <li>If you intentionally want <code>mysqlclient</code> instead, install the platform-specific dependencies first and then run <code>pip install mysqlclient</code>.</li>
>>>>>>> bc0de2c (Updated project files)"""

clean_troubleshooting_item = """                            <li>Install the repository requirements first: <code>pip install -r requirements.txt</code>.</li>
                            <li>The project now uses <code>PyMySQL</code> for MySQL compatibility on Windows.</li>
                            <li>If you intentionally want <code>mysqlclient</code> instead, install the platform-specific dependencies first and then run <code>pip install mysqlclient</code>.</li>"""

content = content.replace(conflict_str, clean_troubleshooting_item)

# Let's save the cleaned and updated content back
with open(filepath, "w", encoding="utf-8") as f:
    f.write(content)

print("Documentation updated successfully!")
