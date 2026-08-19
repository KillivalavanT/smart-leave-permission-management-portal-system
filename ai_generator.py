"""
AI Leave Letter Generator
Template-based NLP for offline-friendly operation
"""
import random
from datetime import datetime

class LeaveLetterGenerator:
    """Generate professional leave letters using templates"""
    
    def __init__(self):
        self.greetings = [
            "Dear Sir/Madam,",
            "Respected Manager,",
            "Dear Reporting Manager,",
            "Dear Team Lead,"
        ]
        
        self.closings = [
            "Thank you for your understanding and consideration.",
            "I appreciate your understanding in this matter.",
            "Thank you for considering my request.",
            "I am grateful for your understanding.",
            "Your consideration in this matter is highly appreciated."
        ]
        
        self.signatures = [
            "Best regards,",
            "Sincerely,",
            "Respectfully,",
            "Kind regards,",
            "Warm regards,"
        ]
    
    def generate_letter(self, employee_name, employee_id, department, leave_type, 
                       start_date, end_date, total_days, reason):
        """Generate a professional leave letter"""
        
        # Format dates
        start_str = start_date.strftime('%d %B %Y') if hasattr(start_date, 'strftime') else start_date
        end_str = end_date.strftime('%d %B %Y') if hasattr(end_date, 'strftime') else end_date
        today_str = datetime.now().strftime('%d %B %Y')
        
        # Get appropriate template based on leave type
        body = self._get_leave_body(leave_type, start_str, end_str, total_days, reason)
        
        # Construct the letter
        letter = f"""
{today_str}

To,
The Manager,
{department} Department

Subject: Application for {leave_type}

{random.choice(self.greetings)}

{body}

{random.choice(self.closings)}

{random.choice(self.signatures)}
{employee_name}
Employee ID: {employee_id}
{department} Department
"""
        return letter.strip()
    
    def _get_leave_body(self, leave_type, start_date, end_date, total_days, reason):
        """Get the body content based on leave type"""
        
        day_word = "day" if total_days == 1 else "days"
        
        templates = {
            'sick': [
                f"I am writing to formally request sick leave for {int(total_days)} {day_word}, from {start_date} to {end_date}. Due to health issues, I am unable to attend office during this period.\n\nReason: {reason}\n\nI have ensured that all my pending tasks are either completed or properly handed over to my colleagues. I will be available on phone for any urgent matters if needed.",
                f"I would like to request medical leave for {int(total_days)} {day_word}, starting from {start_date} until {end_date}. I am not feeling well and need time to recover.\n\nDetails: {reason}\n\nI have informed my team members about my absence and have delegated my responsibilities accordingly.",
            ],
            'casual': [
                f"I am writing to request casual leave for {int(total_days)} {day_word}, from {start_date} to {end_date}, due to some personal matters that require my attention.\n\nReason: {reason}\n\nI have completed all my urgent tasks and briefed my colleagues about the ongoing work. I will ensure minimal disruption to the team's workflow.",
                f"I kindly request your approval for {int(total_days)} {day_word} of casual leave from {start_date} to {end_date}.\n\nPurpose: {reason}\n\nAll my current assignments have been properly managed, and I have arranged for coverage during my absence.",
            ],
            'earned': [
                f"I am writing to request earned/privilege leave for {int(total_days)} {day_word}, from {start_date} to {end_date}.\n\nReason: {reason}\n\nI have planned this leave in advance and have ensured that all my responsibilities will be handled during my absence. My team has been briefed about the ongoing projects.",
                f"I would like to apply for earned leave for a duration of {int(total_days)} {day_word}, starting {start_date} and ending {end_date}.\n\nPurpose: {reason}\n\nI have made necessary arrangements for my work to be covered and will remain reachable for any critical matters.",
            ],
            'emergency': [
                f"I am writing to urgently request emergency leave for {int(total_days)} {day_word}, from {start_date} to {end_date}, due to an unforeseen situation that requires my immediate attention.\n\nReason: {reason}\n\nI apologize for the short notice. I will make every effort to ensure my work is covered during this period.",
                f"Due to an emergency situation, I need to request immediate leave for {int(total_days)} {day_word} from {start_date} to {end_date}.\n\nDetails: {reason}\n\nI understand this is on short notice and will do my best to minimize any impact on the team.",
            ],
            'wfh': [
                f"I am writing to request work from home arrangement for {int(total_days)} {day_word}, from {start_date} to {end_date}.\n\nReason: {reason}\n\nI assure you that I will be fully available during working hours and will complete all my assigned tasks on time. I have the necessary setup at home to work efficiently.",
                f"I would like to request permission to work from home for {int(total_days)} {day_word}, starting {start_date} until {end_date}.\n\nPurpose: {reason}\n\nI will ensure all meetings are attended virtually and all deliverables are met as per schedule.",
            ],
            'comp_off': [
                f"I am writing to request compensatory off for {int(total_days)} {day_word}, from {start_date} to {end_date}, in lieu of the extra hours worked.\n\nReason: {reason}\n\nI have coordinated with my team to ensure smooth operations during my absence.",
                f"I would like to avail compensatory leave for {int(total_days)} {day_word} from {start_date} to {end_date}, as I worked additional hours previously.\n\nDetails: {reason}\n\nMy tasks have been properly delegated during this period.",
            ]
        }
        
        # Default template for unknown leave types
        default_templates = [
            f"I am writing to formally request leave for {int(total_days)} {day_word}, from {start_date} to {end_date}.\n\nReason: {reason}\n\nI have made necessary arrangements for my work during this period and will ensure minimal disruption to the team.",
        ]
        
        leave_key = leave_type.lower().replace(' ', '_').replace('work from home', 'wfh')
        
        # Map common variations
        type_mapping = {
            'sick leave': 'sick',
            'casual leave': 'casual',
            'earned leave': 'earned',
            'emergency leave': 'emergency',
            'work from home': 'wfh',
            'compensatory off': 'comp_off'
        }
        
        leave_key = type_mapping.get(leave_type.lower(), leave_key)
        
        template_list = templates.get(leave_key, default_templates)
        return random.choice(template_list)


# Singleton instance
letter_generator = LeaveLetterGenerator()

def generate_leave_letter(employee_name, employee_id, department, leave_type, 
                         start_date, end_date, total_days, reason):
    """Helper function to generate leave letter"""
    return letter_generator.generate_letter(
        employee_name, employee_id, department, leave_type,
        start_date, end_date, total_days, reason
    )
