#!/usr/bin/env python3
"""
Smart Bookmark Organizer with Incremental Learning
Learns from bookmarks as they're scanned and auto-creates categories
Supports nested/hierarchical categories
"""

import re
import os
import argparse
import json
import hashlib
from collections import defaultdict
from urllib.parse import urlparse
import datetime

class SmartBookmarkOrganizer:
    """Bookmarks organizer with incremental learning capability"""
    
    def __init__(self, learn_dir='bookmarks_learning'):
        self.bookmarks = []
        self.categories = defaultdict(lambda: {
            'name': '',
            'description': '',
            'keywords': [],
            'examples': [],
            'confidence': 0.0,
            'parent': None,  # NEW: Parent category for nesting
            'children': []   # NEW: List of child category names
        })
        self.learn_dir = learn_dir
        self._category_rules = defaultdict(list)
        
        # Auto-create learning directory
        os.makedirs(learn_dir, exist_ok=True)
        
        # Check for existing state
        state_file = os.path.join(learn_dir, 'learning_state.json')
        if os.path.exists(state_file):
            self._load_existing_state(state_file)
        else:
            print(f"  New run - will create learning state in {self.learn_dir}/")
            self._init_default_categories()

    def remove_duplicates(self):
        """Remove duplicate bookmarks based on URL"""
        initial_count = len(self.bookmarks)
        seen_urls = set()
        unique_bookmarks = []
        
        for bookmark in self.bookmarks:
            url = bookmark.get('url', '')
            if url and url not in seen_urls:
                seen_urls.add(url)
                unique_bookmarks.append(bookmark)
        
        self.bookmarks = unique_bookmarks
        removed = initial_count - len(self.bookmarks)
        if removed > 0:
            print(f"✓ Removed {removed} duplicate bookmarks")

    def _load_existing_state(self, state_file):
        """Load existing state if it exists"""
        if os.path.exists(state_file):
            try:
                with open(state_file, 'r') as f:
                    state = json.load(f)
                
                # Load categories with parent relationships
                for name, config in state['categories'].items():
                    self.categories[name] = config
                    # Ensure parent/children fields exist
                    if 'parent' not in self.categories[name]:
                        self.categories[name]['parent'] = None
                    if 'children' not in self.categories[name]:
                        self.categories[name]['children'] = []
                
                # Load category rules
                self._category_rules = state.get('category_rules', {})
                
                # Rebuild children lists from parent references
                self._rebuild_children_lists()
                
                print(f"✓ Loaded existing state from {state_file}")
                print(f"  Active categories: {len(self.categories)}")
                print(f"  Previous bookmarks: {state.get('total_bookmarks', 0)}")
                
            except Exception as e:
                print(f"⚠ Could not load state: {e}")
                # Continue anyway
        else:
            print(f"  New run - will create learning state in {self.learn_dir}/")
    
    def _rebuild_children_lists(self):
        """Rebuild children lists from parent references"""
        # Clear all children lists first
        for name in self.categories:
            self.categories[name]['children'] = []
        
        # Rebuild from parent references
        for name, config in self.categories.items():
            parent = config.get('parent')
            if parent and parent in self.categories:
                if name not in self.categories[parent]['children']:
                    self.categories[parent]['children'].append(name)
    
    def _init_default_categories(self):
        """Initialize with predefined categories (including nested structure)"""
        default_categories = {
            'Programming': {
                'keywords': ['github', 'gitlab', 'stackoverflow', 'python', 'javascript', 'react', 'docker', 'aws', 'linux'],
                'description': 'Programming and development resources',
                'parent': None,
                'children': ['Web Development', 'DevOps', 'Languages']
            },
            'Web Development': {
                'keywords': ['react', 'vue', 'angular', 'frontend', 'backend', 'api', 'css', 'html'],
                'description': 'Web development specific resources',
                'parent': 'Programming',
                'children': []
            },
            'DevOps': {
                'keywords': ['docker', 'kubernetes', 'ci/cd', 'jenkins', 'terraform', 'ansible'],
                'description': 'DevOps and infrastructure',
                'parent': 'Programming',
                'children': []
            },
            'Languages': {
                'keywords': ['python', 'javascript', 'typescript', 'rust', 'go', 'java'],
                'description': 'Programming languages',
                'parent': 'Programming',
                'children': []
            },
            'Hobby': {
                'keywords': ['archery', '3d print', 'cook', 'recipe', 'travel', 'planner', 'outdoor', 'camping'],
                'description': 'Hobbies and interests',
                'parent': None,
                'children': ['Outdoor', 'Creative']
            },
            'Outdoor': {
                'keywords': ['camping', 'hiking', 'fishing', 'outdoor', 'nature'],
                'description': 'Outdoor activities',
                'parent': 'Hobby',
                'children': []
            },
            'Creative': {
                'keywords': ['3d print', 'art', 'craft', 'design', 'diy'],
                'description': 'Creative hobbies',
                'parent': 'Hobby',
                'children': []
            },
            'Reading': {
                'keywords': ['book', 'library', 'wikipedia', 'dictionary', 'theology', 'study', 'education'],
                'description': 'Reading and educational resources',
                'parent': None,
                'children': []
            },
            'Shopping': {
                'keywords': ['amazon', 'ebay', 'shopping', 'store', 'electronics', 'monitor', 'keyboard'],
                'description': 'Shopping and retail',
                'parent': None,
                'children': ['Electronics']
            },
            'Electronics': {
                'keywords': ['electronics', 'monitor', 'keyboard', 'mouse', 'hardware', 'gadgets'],
                'description': 'Electronics shopping',
                'parent': 'Shopping',
                'children': []
            },
            'Entertainment': {
                'keywords': ['anime', 'manga', 'game', 'netflix', 'youtube', 'twitch', 'streaming'],
                'description': 'Entertainment and media',
                'parent': None,
                'children': ['Gaming', 'Streaming']
            },
            'Gaming': {
                'keywords': ['game', 'gaming', 'steam', 'epic', 'gog'],
                'description': 'Gaming resources',
                'parent': 'Entertainment',
                'children': []
            },
            'Streaming': {
                'keywords': ['netflix', 'youtube', 'twitch', 'streaming', 'hulu', 'disney'],
                'description': 'Streaming services',
                'parent': 'Entertainment',
                'children': []
            },
            'Uncategorized': {
                'keywords': [],
                'description': 'Bookmarks that don\'t fit other categories',
                'parent': None,
                'children': []
            }
        }
        
        for name, config in default_categories.items():
            if name not in self.categories:
                # Copy the config and inject the missing required keys
                full_config = config.copy()
                full_config['name'] = name
                if 'examples' not in full_config:
                    full_config['examples'] = []
                if 'confidence' not in full_config:
                    full_config['confidence'] = 0.0
                if 'parent' not in full_config:
                    full_config['parent'] = None
                if 'children' not in full_config:
                    full_config['children'] = []
                
                self.categories[name] = full_config
        
        # Rebuild children lists
        self._rebuild_children_lists()
    
    def parse_html_bookmarks(self, file_path):
        """Parse bookmarks and auto-save learning state"""
        try:
            with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                content = f.read()
            
            print(f"Processing: {file_path}")
            
            bookmarks = self._extract_bookmarks(content)
            self.bookmarks = bookmarks
            # Remove duplicates BEFORE learning
            self.remove_duplicates()

            if bookmarks:
                print(f"✓ Learning {len(bookmarks)} new bookmarks")
                
                # Process each bookmark
                for bookmark in bookmarks:
                    self._learn_from_bookmark(bookmark)
                
                self._update_category_rules()
                
                # AUTO-SAVE after processing
                self._auto_save_state()
                
                self._show_progress()
            
            return len(bookmarks) > 0
            
        except FileNotFoundError:
            print(f"✗ Error: File '{file_path}' not found")
            return False
    
    def _extract_bookmarks(self, content):
        """Extract bookmarks using regex"""
        bookmarks = []
        
        # Main pattern
        pattern1 = r'<A\s+HREF="([^"]*)"([^>]*)(>([^<]+)?<[/]A>)'
        matches = re.findall(pattern1, content, re.IGNORECASE | re.DOTALL)
        
        for match in matches:
            href, attrs, text, content_inside = match[0:4]
            
            href = href.strip()
            if not href or href.startswith('javascript:') or href.startswith('place:'):
                continue
            
            text = text.strip() if text else href.split('/')[-1]
            
            # Parse attributes
            bookmark = {
                'title': text,
                'url': href,
                'date_added': '0',
                'last_visit': '0',
                'last_modified': '0',
                'tags': '',
                'folder': 'Learning'
            }
            
            # Extract date
            date_match = re.search(r'ADD_DATE="([^"]*)"', attrs, re.IGNORECASE)
            if date_match:
                bookmark['date_added'] = date_match.group(1)
            
            # Get folder
            bookmark['folder'] = self._get_folder(href, text)
            
            bookmarks.append(bookmark)
        
        # Fallback pattern if no matches
        if not bookmarks:
            pattern2 = r'<A\s+HREF="([^"]*)">([^<]*)<[/]A>'
            matches = re.findall(pattern2, content, re.IGNORECASE)
            
            for href, text in matches:
                href = href.strip()
                if not href or href.startswith('javascript:'):
                    continue
                
                text = text.strip()
                if not text:
                    text = href.split('/')[-1]
                
                bookmark = {
                    'title': text,
                    'url': href,
                    'date_added': '0',
                    'last_visit': '0',
                    'last_modified': '0',
                    'tags': '',
                    'folder': 'Uncategorized'
                }
                
                bookmarks.append(bookmark)
        
        return bookmarks
    
    def _get_folder(self, href, title):
        """Get folder from URL/domain"""
        domain = urlparse(href).netloc.lower()
        
        domain_map = {
            'github.com': 'GitHub',
            'gitlab.com': 'GitLab',
            'stackoverflow.com': 'StackOverflow',
            'amazon.com': 'Amazon',
            'wikipedia.org': 'Wikipedia',
            'youtube.com': 'YouTube',
            'netflix.com': 'Netflix',
            'hulu.com': 'Hulu',
            'crunchyroll.com': 'Crunchyroll',
            'reddit.com': 'Reddit',
            'twitch.tv': 'Twitch'
        }
        
        return domain_map.get(domain, 'Uncategorized')

    def _get_folder_from_content(self, content, href, title):
        """Extract folder from HTML context"""
        try:
            bookmark_pos = content.find(f'<A HREF="{href}"')
            if bookmark_pos == -1:
                return "Uncategorized"
            
            start_search = max(0, bookmark_pos - 1000)
            context = content[start_search:bookmark_pos]
            
            h3_match = re.search(r'<H3[^>]*>([^<]+)</H3>', context, re.IGNORECASE)
            if h3_match:
                folder = h3_match.group(1).strip()
                if folder:
                    # Normalize folder name
                    return self._normalize_folder(folder)
            
            # Default based on URL/domain
            domain = urlparse(href).netloc.lower()
            domain_map = {
                'github.com': 'GitHub',
                'gitlab.com': 'GitLab',
                'stackoverflow.com': 'StackOverflow',
                'amazon.com': 'Amazon',
                'wikipedia.org': 'Wikipedia',
                'youtube.com': 'YouTube',
                'netflix.com': 'Netflix',
                'hulu.com': 'Hulu',
                'crunchyroll.com': 'Crunchyroll',
                'reddit.com': 'Reddit',
                'twitch.tv': 'Twitch'
            }
            
            if domain in domain_map:
                return domain_map[domain]
            
            return "Uncategorized"
            
        except Exception:
            return "Uncategorized"
    
    def _normalize_folder(self, folder):
        """Normalize folder name"""
        if not folder:
            return "Uncategorized"
        
        # Remove trailing spaces and slashes
        folder = folder.rstrip().rstrip('/')
        
        # Clean up multiple spaces
        folder = ' '.join(folder.split())
        
        # Capitalize first letter, lowercase rest
        if folder:
            folder = folder[0].upper() + folder[1:].lower()
        
        return folder
    
    def _learn_from_bookmark(self, bookmark):
        """Learn from bookmark and update categories"""
        url = bookmark['url'].lower()
        title = bookmark['title'].lower()
        combined = f" {url} {title} "
        
        # Find matching category (now considers hierarchy)
        category = self._find_category(bookmark)
        
        if category:
            # Extract keywords from bookmark
            keywords = self._extract_keywords(combined)
            
            # Add to category
            if category in self.categories:
                # Add new keywords
                for kw in keywords:
                    if kw not in self.categories[category]['keywords']:
                        self.categories[category]['keywords'].append(kw)
                
                # Add bookmark to examples
                if len(self.categories[category]['examples']) < 10:
                    self.categories[category]['examples'].append({
                        'title': bookmark['title'][:50],
                        'url': bookmark['url'],
                        'date': bookmark.get('date_added', '0')
                    })
                
                # Update confidence
                self.categories[category]['confidence'] = min(
                    1.0,
                    self.categories[category].get('confidence', 0) + 0.1
                )
                
                # Assign bookmark to category
                bookmark['folder'] = category
        
        else:
            # No matching category, keep in Uncategorized
            bookmark['folder'] = 'Uncategorized'

    def _find_category(self, bookmark):
        """Find best matching category (considers hierarchy - children first)"""
        url = bookmark['url'].lower()
        title = bookmark['title'].lower()
        combined = f" {url} {title} "
        
        best_score = -1
        best_category = None
        
        # First, check all categories (children will naturally score higher with specific keywords)
        for category_name, config in self.categories.items():
            if category_name == 'Uncategorized':
                continue
            
            score = 0
            
            # Check keywords (specific child keywords will match better)
            for keyword in config['keywords']:
                if keyword.lower() in combined:
                    score += 1
            
            # Bonus for child categories with parent match
            parent = config.get('parent')
            if parent and parent in self.categories:
                # If parent also matches, give slight bonus to child
                parent_keywords = self.categories[parent].get('keywords', [])
                parent_match = any(kw.lower() in combined for kw in parent_keywords)
                if parent_match:
                    score += 0.3
            
            # Check confidence
            if config.get('confidence', 0) > 0.3:
                score += config['confidence'] * 0.5
            
            # Slight bonus for more specific (deeper) categories
            depth = self._get_category_depth(category_name)
            score += depth * 0.1
            
            if score > best_score:
                best_score = score
                best_category = category_name
        
        return best_category
    
    def _get_category_depth(self, category_name):
        """Get depth of category in hierarchy"""
        depth = 0
        current = category_name
        while current and current in self.categories:
            parent = self.categories[current].get('parent')
            if parent:
                depth += 1
                current = parent
            else:
                break
        return depth
    
    def _find_best_category(self, bookmark):
        """Find best matching category for bookmark"""
        url = bookmark['url'].lower()
        title = bookmark['title'].lower()
        tags = bookmark.get('tags', '').lower()
        
        combined = f" {url} {title} {tags} "
        
        best_score = -1
        best_category = None
        
        for category_name, category_config in self.categories.items():
            if category_name == 'Uncategorized':
                continue
            
            score = 0
            for keyword in category_config['keywords']:
                if keyword.lower() in combined:
                    score += 1
            
            # Check if category has confidence
            if category_config.get('confidence', 0) > 0.5:
                score += category_config['confidence'] * 2
            
            # Check category examples for similar bookmarks
            examples = category_config.get('examples', [])
            for example in examples[:5]:  # Check first 5 examples
                example_text = f" {example['url']} {example.get('title', '')} "
                for keyword in category_config['keywords']:
                    if keyword.lower() in example_text and score < 5:
                        score += 0.5
            
            # Bonus for child categories
            depth = self._get_category_depth(category_name)
            score += depth * 0.1
            
            if score > best_score:
                best_score = score
                best_category = category_name
        
        return best_category
    
    def _extract_keywords(self, text):
        """Extract keywords from text"""
        keywords = []
        text_lower = text.lower()
        
        # Common keywords to detect
        keyword_list = [
            'github', 'gitlab', 'python', 'javascript', 'react', 'docker',
            'archery', 'cook', 'recipe', 'travel', 'wikipedia', 'study',
            'amazon', 'ebay', 'anime', 'manga', 'netflix', 'youtube',
            'game', 'movie', 'twitch', 'streaming', 'kubernetes', 'vue',
            'angular', 'frontend', 'backend', 'camping', 'hiking', '3d print'
        ]
        
        for kw in keyword_list:
            if kw in text_lower and kw not in keywords:
                keywords.append(kw)
        
        return keywords
    
    def _update_category_rules(self):
        """Update category rules"""
        for bookmark in self.bookmarks:
            category = bookmark.get('folder', 'Uncategorized')
            
            # Extract keywords
            keywords = self._extract_keywords(
                f"{bookmark['url']} {bookmark['title']}"
            )
            
            for kw in keywords:
                if category not in self._category_rules:
                    self._category_rules[category] = []
                if kw not in self._category_rules[category]:
                    self._category_rules[category].append(kw)
    
    def _show_progress(self):
        """Show learning progress with hierarchy"""
        print("\n" + "="*60)
        print("LEARNING PROGRESS")
        print("="*60)
        
        # Show root categories first
        root_categories = [name for name, config in self.categories.items() 
                          if not config.get('parent')]
        
        for category in sorted(root_categories):
            self._display_category_tree(category, indent=0)
        
        print(f"\nTotal bookmarks: {len(self.bookmarks)}")
        print(f"Categories: {len(self.categories)}")
        print("="*60)
    
    def _display_category_tree(self, category_name, indent=0):
        """Display category with its children recursively"""
        if category_name not in self.categories:
            return
        
        config = self.categories[category_name]
        prefix = "  " * indent
        
        if config['confidence'] > 0.2 or indent == 0:
            icon = "📁" if not config.get('parent') else "  ↳"
            print(f"{prefix}{icon} {category_name}")
            print(f"{prefix}   Keywords: {len(config['keywords'])}")
            print(f"{prefix}   Examples: {len(config['examples'])}")
            print(f"{prefix}   Confidence: {config['confidence']:.2%}")
            
            # Show children
            for child in config.get('children', []):
                self._display_category_tree(child, indent + 1)
    
    def _auto_save_state(self):
        """Auto-save learning state"""
        try:
            state_file = os.path.join(self.learn_dir, 'learning_state.json')
            
            # Ensure directory exists
            os.makedirs(self.learn_dir, exist_ok=True)
            
            state = {
                'categories': {},
                'category_rules': {},
                'total_bookmarks': len(self.bookmarks),
                'last_learned': datetime.datetime.now().isoformat(),
                'state_version': '2.0'  # Updated version for nested categories
            }
            
            for name, config in self.categories.items():
                state['categories'][name] = {
                    'name': config['name'],
                    'description': config['description'],
                    'keywords': config['keywords'],
                    'examples': config['examples'][:10],
                    'confidence': config['confidence'],
                    'parent': config.get('parent'),  # Save parent relationship
                    'children': config.get('children', [])  # Save children list
                }
            
            # Save state
            with open(state_file, 'w') as f:
                json.dump(state, f, indent=2, ensure_ascii=False)
            
            print(f"  ✓ Auto-saved state to {state_file}")
            print(f"  ✓ File size: {os.path.getsize(state_file)} bytes")
            
        except Exception as e:
            print(f"  ⚠ Could not save state: {e}")
    
    def _show_learning_progress(self):
        """Show learning progress with hierarchy"""
        print("\n" + "="*60)
        print("LEARNING PROGRESS")
        print("="*60)
        
        # Show root categories first
        root_categories = [name for name, config in self.categories.items() 
                          if not config.get('parent')]
        
        for category in sorted(root_categories):
            self._display_category_tree(category, indent=0)
        
        print(f"\nTotal bookmarks learned: {len(self.bookmarks)}")
        active_categories = len([c for c in self.categories.values() if c['confidence'] > 0.3])
        print(f"Active categories: {active_categories}")
    
    def save_learning_state(self, filepath=None):
        """Save learning state to file"""
        # Create directory if it doesn't exist
        if filepath is None:
            filepath = os.path.join(self.learn_dir, 'learning_state.json')
        
        # Ensure directory exists
        os.makedirs(os.path.dirname(filepath), exist_ok=True)
        
        # Save categories and learning state
        state = {
            'categories': {},
            'category_rules': {},
            'total_bookmarks': len(self.bookmarks),
            'last_learned': datetime.datetime.now().isoformat(),
            'state_version': '2.0'
        }
        
        for name, config in self.categories.items():
            state['categories'][name] = {
                'name': config['name'],
                'description': config['description'],
                'keywords': config['keywords'],
                'examples': config['examples'][:10],
                'confidence': config['confidence'],
                'parent': config.get('parent'),
                'children': config.get('children', [])
            }
        
        for category, rules in self._category_rules.items():
            state['category_rules'][category] = rules
        
        try:
            with open(filepath, 'w') as f:
                json.dump(state, f, indent=2, ensure_ascii=False)
            
            print(f"✓ Saved learning state to {filepath}")
            print(f"  File size: {os.path.getsize(filepath)} bytes")
            return True
            
        except IOError as e:
            print(f"✗ Error saving state: {e}")
            return False
        except PermissionError as e:
            print(f"✗ Permission denied: {filepath}")
            return False
        
    def load_learning_state(self, filepath):
        """Load learning state from file"""
        try:
            with open(filepath, 'r') as f:
                state = json.load(f)
            
            # Load categories with parent relationships
            for name, config in state['categories'].items():
                self.categories[name] = config
                # Ensure parent/children fields exist
                if 'parent' not in self.categories[name]:
                    self.categories[name]['parent'] = None
                if 'children' not in self.categories[name]:
                    self.categories[name]['children'] = []
            
            # Load category rules
            self._category_rules = state.get('category_rules', {})
            
            # Rebuild children lists
            self._rebuild_children_lists()
            
            print(f"✓ Loaded learning state from {filepath}")
            print(f"  Loaded {len(self.categories)} categories")
            print(f"  Last learned: {state.get('last_learned', 'N/A')}")
            
            return True
            
        except FileNotFoundError:
            print(f"✗ Learning state file not found: {filepath}")
            return False
        except json.JSONDecodeError:
            print(f"✗ Invalid JSON in learning state file")
            return False
        except Exception as e:
            print(f"✗ Error loading state: {e}")
            return False

    def create_category(self, name, keywords, description='', parent=None):
        """Create a new category (optionally as subcategory)"""
        self.categories[name] = {
            'name': name,
            'description': description or f'Category created on {datetime.datetime.now().strftime("%Y-%m-%d")}',
            'keywords': keywords,
            'examples': [],
            'bookmarks': [],
            'confidence': 0.0,
            'parent': parent,
            'children': []
        }
        
        # Add to parent's children list
        if parent and parent in self.categories:
            if name not in self.categories[parent]['children']:
                self.categories[parent]['children'].append(name)
        
        parent_info = f" (under {parent})" if parent else ""
        print(f"✓ Created category: {name}{parent_info}")
        print(f"   Keywords: {', '.join(keywords[:5])}")
        return True
    
    def create_subcategory(self, parent_name, subcategory_name, keywords, description=''):
        """Create a subcategory under an existing parent category"""
        if parent_name not in self.categories:
            print(f"✗ Parent category '{parent_name}' not found")
            return False
        
        self.categories[subcategory_name] = {
            'name': subcategory_name,
            'description': description or f'Subcategory of {parent_name}',
            'keywords': keywords,
            'examples': [],
            'bookmarks': [],
            'confidence': 0.0,
            'parent': parent_name,
            'children': []
        }
        
        # Add to parent's children list
        if subcategory_name not in self.categories[parent_name]['children']:
            self.categories[parent_name]['children'].append(subcategory_name)
        
        print(f"✓ Created subcategory: {subcategory_name} under {parent_name}")
        print(f"   Keywords: {', '.join(keywords[:5])}")
        return True

    def show_summary(self):
        """Show summary with hierarchy"""
        print("\n" + "="*60)
        print("LEARNING SUMMARY")
        print("="*60)
        
        print(f"📁 Bookmarks processed: {len(self.bookmarks)}")
        print(f"📁 Categories: {len(self.categories)}")
        print(f"📁 Learn directory: {self.learn_dir}")
        
        # Show root categories first
        root_categories = [name for name, config in self.categories.items() 
                          if not config.get('parent')]
        
        for category in sorted(root_categories):
            self._display_category_summary(category, indent=0)
        
        # Check if state file exists
        state_file = os.path.join(self.learn_dir, 'learning_state.json')
        print(f"\n✓ State file: {state_file}")
        if os.path.exists(state_file):
            print(f"✓ File size: {os.path.getsize(state_file)} bytes")
        else:
            print("✗ State file not found")
    
    def _display_category_summary(self, category_name, indent=0):
        """Display category summary with its children recursively"""
        if category_name not in self.categories:
            return
        
        config = self.categories[category_name]
        prefix = "  " * indent
        
        if config['confidence'] > 0.2 or indent == 0:
            bookmark_count = sum(1 for b in self.bookmarks if b.get('folder') == category_name)
            icon = "📁" if not config.get('parent') else "  ↳"
            print(f"\n{prefix}{icon} {category_name}:")
            print(f"{prefix}   Keywords: {config['keywords'][:5]}")
            print(f"{prefix}   Confidence: {config['confidence']:.2%}")
            print(f"{prefix}   Bookmarks: {bookmark_count}")
            
            # Show children
            for child in config.get('children', []):
                self._display_category_summary(child, indent + 1)

    # Helper methods for export
    def _export_to_html(self, output_file):
        """Export to HTML with nested folder structure"""
        try:
            with open(output_file, 'w') as f:
                f.write('<!DOCTYPE NETSCAPE-Bookmark-file-1>\n')
                f.write('<HTML><HEAD><TITLE>Bookmarks</TITLE></HEAD><BODY>\n')
                f.write('<H1>Bookmarks</H1>\n')
                f.write('<DL><p>\n')
                
                # Get root categories
                root_categories = [name for name, config in self.categories.items() 
                                  if not config.get('parent')]
                
                for category in sorted(root_categories):
                    self._export_category_html(f, category, indent=0)
                
                f.write('</DL><p>\n')
                f.write('</BODY></HTML>')
            
            print(f"✓ Exported to {output_file}")
            return True
            
        except Exception as e:
            print(f"✗ Export error: {e}")
            return False
    
    def _export_category_html(self, f, category_name, indent=0):
        """Export category and its children to HTML"""
        if category_name not in self.categories:
            return
        
        config = self.categories[category_name]
        bookmarks = [b for b in self.bookmarks if b.get('folder') == category_name]
        
        # Only create folder if there are bookmarks or children
        has_children = len(config.get('children', [])) > 0
        
        if bookmarks or has_children:
            prefix = "    " * indent
            f.write(f'{prefix}<DT><H3>{category_name}</H3>\n')
            f.write(f'{prefix}<DL><p>\n')
            
            # Export bookmarks in this category
            for bookmark in sorted(bookmarks, key=lambda x: x.get('date_added', '0'), reverse=True):
                tag_attr = f' TAGS="{bookmark.get("tags", "")}"' if bookmark.get('tags') else ''
                f.write(f'{prefix}    <DT><A HREF="{bookmark["url"]}"{tag_attr}')
                f.write(f' ADD_DATE="{bookmark.get("date_added", "0")}"')
                f.write(f' LAST_VISIT="{bookmark.get("last_visit", "0")}"')
                f.write(f' LAST_MODIFIED="{bookmark.get("last_modified", "0")}">')
                f.write(f'{bookmark["title"]}</A>\n')
            
            # Export children categories
            for child in config.get('children', []):
                self._export_category_html(f, child, indent + 1)
            
            f.write(f'{prefix}</DL><p>\n')

    def _export_to_json(self, output_file):
        """Export to JSON with hierarchy"""
        try:
            state = {
                'total_bookmarks': len(self.bookmarks),
                'categories': {}
            }
            
            # Get root categories
            root_categories = [name for name, config in self.categories.items() 
                              if not config.get('parent')]
            
            for category in sorted(root_categories):
                state['categories'][category] = self._build_category_json(category)
            
            with open(output_file, 'w') as f:
                json.dump(state, f, indent=2)
            
            print(f"✓ Exported to {output_file}")
            return True
            
        except Exception as e:
            print(f"✗ JSON export error: {e}")
            return False
    
    def _build_category_json(self, category_name):
        """Build JSON structure for category with children"""
        if category_name not in self.categories:
            return {}
        
        config = self.categories[category_name]
        bookmarks = [b for b in self.bookmarks if b.get('folder') == category_name]
        
        category_data = {
            'name': config['name'],
            'description': config['description'],
            'keywords': config['keywords'],
            'examples': config['examples'][:10],
            'confidence': config['confidence'],
            'bookmarks': bookmarks,
            'children': {}
        }
        
        # Add children recursively
        for child in config.get('children', []):
            category_data['children'][child] = self._build_category_json(child)
        
        return category_data

def main():
    parser = argparse.ArgumentParser(description='Smart Bookmark Organizer with Incremental Learning')
    parser.add_argument('input_file', help='Input HTML bookmarks file')
    parser.add_argument('-o', '--output', default='organized_bookmarks.html', help='Output HTML file')
    parser.add_argument('--json-output', help='Output JSON file')
    parser.add_argument('--no-save', action='store_true', help='Disable auto-save of learning state')
    parser.add_argument('--remove-duplicates', action='store_true', help='Remove duplicate URLs')
    parser.add_argument('--load-state', action='store_true', help='Load existing learning state')
    parser.add_argument('--state-file', help='Specific learning state file path to load')
    parser.add_argument('--show-summary', action='store_true', help='Show learning summary')
    parser.add_argument('--create-category', nargs=3, metavar=('NAME', 'KEYWORDS', 'DESCRIPTION'),
                       help='Create a new category (Keywords should be comma-separated)')
    parser.add_argument('--create-subcategory', nargs=4, metavar=('PARENT', 'NAME', 'KEYWORDS', 'DESCRIPTION'),
                       help='Create a subcategory under existing parent')
    
    args = parser.parse_args()
    
    if not os.path.exists(args.input_file):
        print(f"✗ Error: File '{args.input_file}' not found")
        return
    
    # Create organizer
    organizer = SmartBookmarkOrganizer()
    
    # Load existing state explicitly if requested
    if args.load_state:
        state_file = args.state_file or os.path.join(organizer.learn_dir, 'learning_state.json')
        organizer.load_learning_state(state_file)
    
    # Create new category
    if args.create_category:
        name = args.create_category[0]
        keywords = args.create_category[1].split(',')
        description = args.create_category[2]
        organizer.create_category(name, keywords, description)
    
    # Create subcategory
    if args.create_subcategory:
        parent = args.create_subcategory[0]
        name = args.create_subcategory[1]
        keywords = args.create_subcategory[2].split(',')
        description = args.create_subcategory[3]
        organizer.create_subcategory(parent, name, keywords, description)
    
    # Parse the bookmarks (This handles the learning process)
    if not organizer.parse_html_bookmarks(args.input_file):
        return
    
    # Optional Operations
    if not args.no_save:
        organizer.save_learning_state()
    
    if args.show_summary:
        organizer.show_summary()
    
    # Exports
    organizer._export_to_html(args.output)
    
    if args.json_output:
        organizer._export_to_json(args.json_output)
    
    print(f"\n{'='*60}")
    print(f"✓ COMPLETE! {len(organizer.bookmarks)} unique bookmarks processed.")
    print(f"  Active Categories: {len(organizer.categories)}")
    print(f"  Output saved to: {args.output}")

if __name__ == "__main__":
    main()
