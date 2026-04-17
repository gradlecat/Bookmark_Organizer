#!/usr/bin/env python3
"""
Smart Bookmark Organizer with Incremental Learning
Learns from bookmarks as they're scanned and auto-creates categories
"""

import re
import os
import argparse
import json
import hashlib
from collections import defaultdict
from urllib.parse import urlparse
import datetime

class LearningBookmarkOrganizer:
    """Bookmarks organizer with incremental learning capability"""
    
    def __init__(self, learn_dir=None):
        self.bookmarks = []
        self.categories = defaultdict(lambda: {
            'name': '',
            'description': '',
            'keywords': [],
            'examples': [],
            'bookmarks': [],
            'confidence': 0.0
        })
        self.learn_dir = learn_dir or 'bookmarks_learning'
        self._folder_cache = defaultdict(int)
        self._category_rules = defaultdict(list)
        
        # Ensure learning directory exists
        os.makedirs(self.learn_dir, exist_ok=True)
        
    def _init_default_categories(self):
        """Initialize with predefined categories"""
        default_categories = {
            'Programming': {
                'keywords': ['github', 'gitlab', 'stackoverflow', 'python', 'javascript', 'react', 'docker', 'aws', 'linux'],
                'description': 'Programming and development resources'
            },
            'Hobby': {
                'keywords': ['archery', '3d print', 'cook', 'recipe', 'travel', 'planner', 'outdoor', 'camping'],
                'description': 'Hobbies and interests'
            },
            'Reading': {
                'keywords': ['book', 'library', 'wikipedia', 'dictionary', 'theology', 'study', 'education'],
                'description': 'Reading and educational resources'
            },
            'Shopping': {
                'keywords': ['amazon', 'ebay', 'shopping', 'store', 'electronics', 'monitor', 'keyboard'],
                'description': 'Shopping and retail'
            },
            'Entertainment': {
                'keywords': ['anime', 'manga', 'game', 'netflix', 'youtube', 'twitch', 'streaming'],
                'description': 'Entertainment and media'
            },
            'Uncategorized': {
                'keywords': [],
                'description': 'Bookmarks that don\'t fit other categories'
            }
        }
        
        for name, config in default_categories.items():
            if name not in self.categories:
                self.categories[name] = config.copy()
    
    def parse_html_bookmarks(self, file_path):
            """Parse bookmarks with incremental learning"""
            try:
                # Ensure learning directory exists
                os.makedirs(self.learn_dir, exist_ok=True)
                
                with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                    content = f.read()
                
                print(f"Learning from: {file_path}")
                print(f"  Learn directory: {self.learn_dir}")
                
                bookmarks = self._extract_bookmarks(content)
                self.bookmarks = bookmarks
                
                if bookmarks:
                    print(f"✓ Learning {len(bookmarks)} new bookmarks")
                    
                    # Process each bookmark
                    for bookmark in bookmarks:
                        self._learn_from_bookmark(bookmark)
                    
                    self._update_category_rules()
                    self._show_learning_progress()
                
                return len(bookmarks) > 0
                
            except FileNotFoundError:
                print(f"✗ Error: File '{file_path}' not found")
                return False
            except Exception as e:
                print(f"✗ Error: {e}")
                import traceback
                traceback.print_exc()
                return False
    
    def _extract_bookmarks(self, content):
        """Extract bookmarks using regex"""
        bookmarks = []
        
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
                'folder': 'Learning'  # Will be assigned
            }
            
            # Extract attributes
            date_match = re.search(r'ADD_DATE="([^"]*)"', attrs, re.IGNORECASE)
            if date_match:
                bookmark['date_added'] = date_match.group(1)
            
            visit_match = re.search(r'LAST_VISIT="([^"]*)"', attrs, re.IGNORECASE)
            if visit_match:
                bookmark['last_visit'] = visit_match.group(1)
            
            modified_match = re.search(r'LAST_MODIFIED="([^"]*)"', attrs, re.IGNORECASE)
            if modified_match:
                bookmark['last_modified'] = modified_match.group(1)
            
            tags_match = re.search(r'TAGS="([^"]*)"', attrs, re.IGNORECASE)
            if tags_match:
                bookmark['tags'] = tags_match.group(1)
            
            # Get folder from context
            bookmark['folder'] = self._get_folder_from_content(content, href, text)
            
            # Avoid duplicates
            seen = set(b['url'] for b in bookmarks)
            if href not in seen:
                bookmarks.append(bookmark)
        
        # Fallback pattern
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
        """Learn from a single bookmark"""
        url = bookmark['url'].lower()
        title = bookmark['title'].lower()
        tags = bookmark.get('tags', '').lower()
        
        # Combine all text for analysis
        combined = f" {url} {title} {tags} "
        
        # Find matching category
        matched_category = self._find_best_category(bookmark)
        
        # Update category confidence
        if matched_category and matched_category in self.categories:
            # Add keywords from bookmark to category
            keywords = self._extract_keywords(url, title, tags)
            for keyword in keywords:
                if keyword not in self.categories[matched_category]['keywords']:
                    self.categories[matched_category]['keywords'].append(keyword)
            
            # Add bookmark to category examples
            self.categories[matched_category]['examples'].append({
                'title': bookmark['title'][:50],
                'url': bookmark['url'],
                'date': bookmark.get('date_added', '0')
            })
            
            # Update confidence
            self.categories[matched_category]['confidence'] = min(
                1.0,
                self.categories[matched_category].get('confidence', 0) + 0.1
            )
        
        # Assign bookmark to category
        bookmark['folder'] = matched_category or 'Uncategorized'
        
        return matched_category
    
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
                if keyword.lower() in example_text and score < 5:
                    score += 0.5
            
            if score > best_score:
                best_score = score
                best_category = category_name
        
        return best_category
    
    def _extract_keywords(self, url, title, tags):
        """Extract keywords from bookmark content"""
        keywords = []
        url_lower = url.lower()
        title_lower = title.lower()
        tags_lower = tags.lower()
        
        # Common keywords
        common_keywords = {
            'programming': ['python', 'javascript', 'java', 'c++', 'c', 'go', 'rust', 'ruby', 'php'],
            'hobby': ['archery', 'bow', 'cook', 'recipe', 'travel', 'camping', 'outdoor'],
            'reading': ['book', 'read', 'learn', 'study', 'education'],
            'shopping': ['amazon', 'ebay', 'buy', 'store', 'product'],
            'entertainment': ['anime', 'game', 'stream', 'movie', 'tv', 'youtube']
        }
        
        combined = f" {url_lower} {title_lower} {tags_lower} "
        
        for category, keyword_list in common_keywords.items():
            for kw in keyword_list:
                if kw in combined:
                    keywords.append(kw)
        
        return keywords
    
    def _update_category_rules(self):
        """Update category rules based on learned bookmarks"""
        for bookmark in self.bookmarks:
            category = bookmark.get('folder', 'Uncategorized')
            
            # Extract new keywords from bookmark URL
            url_keywords = self._extract_keywords(
                bookmark['url'],
                bookmark['title'],
                bookmark.get('tags', '')
            )
            
            # Add keywords to category rules
            for kw in url_keywords:
                if kw not in self._category_rules[category]:
                    self._category_rules[category].append(kw)
    
    def _show_learning_progress(self):
        """Show learning progress"""
        print("\n" + "="*60)
        print("LEARNING PROGRESS")
        print("="*60)
        
        for category in sorted(self.categories.keys()):
            config = self.categories[category]
            print(f"\n📁 {category}")
            print(f"   Keywords: {len(config['keywords'])}")
            print(f"   Examples: {len(config['examples'])}")
            print(f"   Confidence: {config['confidence']:.2%}")
            if config['keywords']:
                print(f"   Sample keywords: {', '.join(config['keywords'][:5])}")
        
        print(f"\nTotal bookmarks learned: {len(self.bookmarks)}")
        print(f"Active categories: {len([c for c in self.categories.values() if c['confidence'] > 0.3])}")
    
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
            'last_learned': datetime.datetime.now().isoformat()
        }
        
        for name, config in self.categories.items():
            state['categories'][name] = {
                'name': config['name'],
                'description': config['description'],
                'keywords': config['keywords'],
                'examples': config['examples'][:10],  # Save first 10 examples
                'confidence': config['confidence']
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
            # Ensure directory exists
            os.makedirs(os.path.dirname(filepath), exist_ok=True)
            
            with open(filepath, 'r') as f:
                state = json.load(f)
            
            # Load categories
            for name, config in state['categories'].items():
                self.categories[name] = config
            
            # Load category rules
            self._category_rules = state.get('category_rules', {})
            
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
    
    def _show_learning_progress(self):
        """Show learning progress"""
        print("\n" + "="*60)
        print("LEARNING PROGRESS")
        print("="*60)
        
        for category in sorted(self.categories.keys()):
            config = self.categories[category]
            print(f"\n📁 {category}")
            print(f"   Keywords: {len(config['keywords'])}")
            print(f"   Examples: {len(config['examples'])}")
            print(f"   Confidence: {config['confidence']:.2%}")
            if config['keywords']:
                print(f"   Sample keywords: {', '.join(config['keywords'][:5])}")
        
        print(f"\nTotal bookmarks learned: {len(self.bookmarks)}")
        active_categories = len([c for c in self.categories.values() if c['confidence'] > 0.3])
        print(f"Active categories: {active_categories}")

    def create_category(self, name, keywords, description=''):
        """Create a new category"""
        self.categories[name] = {
            'name': name,
            'description': description or f'Category created on {datetime.datetime.now().strftime("%Y-%m-%d")}',
            'keywords': keywords,
            'examples': [],
            'bookmarks': [],
            'confidence': 0.0
        }
        
        print(f"✓ Created category: {name}")
        print(f"   Keywords: {', '.join(keywords[:5])}")
        return True
    
    def export_to_html(self, output_file):
        """Export with learning categories"""
        try:
            with open(output_file, 'w', encoding='utf-8') as f:
                f.write('<!DOCTYPE NETSCAPE-Bookmark-file-1>\n')
                f.write('<HTML><HEAD><TITLE>Bookmarks</TITLE></HEAD><BODY>\n')
                f.write('<UL>\n')
                
                for category in sorted(self.categories.keys()):
                    bookmarks = [b for b in self.bookmarks if b.get('folder') == category]
                    if not bookmarks:
                        continue
                    
                    f.write(f'<LI><DT><H3>{category}</H3><DL><p>\n')
                    
                    for bookmark in sorted(bookmarks, key=lambda x: x.get('date_added', '0'), reverse=True):
                        subfolder = bookmark.get('folder', category)
                        is_nested = '>' in subfolder
                        
                        if is_nested:
                            child = subfolder.split('>')[1]
                            f.write(f'<DT><H3>{child}</H3><DL><p>\n')
                        
                        tag_attr = f' TAGS="{bookmark.get("tags", "")}"' if bookmark.get('tags') else ''
                        f.write(f'<DT><A HREF="{bookmark["url"]}"{tag_attr}>')
                        f.write(f'ADD_DATE="{bookmark.get("date_added", "0")}"')
                        f.write(f' LAST_VISIT="{bookmark.get("last_visit", "0")}"')
                        f.write(f' LAST_MODIFIED="{bookmark.get("last_modified", "0")}">')
                        f.write(f'{bookmark["title"]}</A>\n')
                        
                        if is_nested:
                            f.write('</DL><p>\n')
                    
                    f.write('</DL><p>\n')
                
                f.write('</UL></BODY></HTML>')
            
            print(f"✓ Exported to {output_file}")
            return True
            
        except Exception as e:
            print(f"✗ Export error: {e}")
            return False
    
    def show_summary(self):
        """Show current state"""
        print("\n" + "="*60)
        print("LEARNING ORGANIZER SUMMARY")
        print("="*60)
        
        print(f"Bookmarks learned: {len(self.bookmarks)}")
        print(f"Active categories: {len([c for c in self.categories.values() if c['confidence'] > 0.3])}")
        
        for category in sorted(self.categories.keys()):
            config = self.categories[category]
            if config['confidence'] > 0.3:
                bookmark_count = sum(1 for b in self.bookmarks if b.get('folder') == category)
                print(f"\n  📁 {category}")
                print(f"     Keywords: {len(config['keywords'])}")
                print(f"     Examples: {len(config['examples'])}")
                print(f"     Confidence: {config['confidence']:.2%}")
                print(f"     Bookmarks: {bookmark_count}")
        
        print(f"\nLearn directory: {self.learn_dir}")
        print(f"State file: {os.path.join(self.learn_dir, 'learning_state.json')}")
        
        # Check if state file exists
        state_file = os.path.join(self.learn_dir, 'learning_state.json')
        if os.path.exists(state_file):
            print(f"✓ State file exists: {state_file}")
        else:
            print(f"✗ State file not found: {state_file}")

def main():
    parser = argparse.ArgumentParser(description='Learning Bookmark Organizer')
    parser.add_argument('input_file', help='Input HTML bookmarks file')
    parser.add_argument('-o', '--output', default='learned_bookmarks.html', help='Output file')
    parser.add_argument('--json-output', help='Output JSON file')
    parser.add_argument('--remove-duplicates', action='store_true', help='Remove duplicate URLs')
    parser.add_argument('--save-state', action='store_true', help='Save learning state')
    parser.add_argument('--load-state', action='store_true', help='Load existing learning state')
    parser.add_argument('--state-file', help='Learning state file path')
    parser.add_argument('--show-summary', action='store_true', help='Show learning summary')
    parser.add_argument('--create-category', nargs=3, metavar=('NAME', 'KEYWORDS', 'DESCRIPTION'),
                       help='Create a new category')
    
    args = parser.parse_args()
    
    if not os.path.exists(args.input_file):
        print(f"✗ Error: File '{args.input_file}' not found")
        return
    
    # Create organizer
    organizer = LearningBookmarkOrganizer()
    
    # Load existing state
    if args.load_state:
        state_file = args.state_file or os.path.join(organizer.learn_dir, 'learning_state.json')
        organizer.load_learning_state(state_file)
    
    # Create new category
    if args.create_category:
        name = args.create_category[0]
        keywords = args.create_category[1].split(',')
        description = args.create_category[2]
        organizer.create_category(name, keywords, description)
    
    # Parse
    if not organizer.parse_html_bookmarks(args.input_file):
        return
    
    # Remove duplicates
    if args.remove_duplicates:
        organizer.remove_duplicates()
    
    # Save learning state
    if args.save_state:
        organizer.save_learning_state()
    
    # Show summary
    if args.show_summary:
        organizer.show_summary()
    
    # Export
    organizer.export_to_html(args.output)
    
    if args.json_output:
        # Export to JSON
        state = {
            'total_bookmarks': len(organizer.bookmarks),
            'categories': {}
        }
        
        for category in sorted(organizer.categories.keys()):
            config = organizer.categories[category]
            bookmarks = [b for b in organizer.bookmarks if b.get('folder') == category]
            state['categories'][category] = {
                'name': config['name'],
                'description': config['description'],
                'keywords': config['keywords'],
                'examples': config['examples'][:10],
                'confidence': config['confidence'],
                'bookmarks': bookmarks
            }
        
        with open(args.json_output, 'w') as f:
            json.dump(state, f, indent=2)
        
        print(f"✓ Exported to {args.json_output}")
    
    print(f"\n{'='*60}")
    print(f"✓ COMPLETE! {len(organizer.bookmarks)} unique bookmarks")
    print(f"  Categories: {len(organizer.categories)}")
    print(f"  Output: {args.output}")


if __name__ == "__main__":
    main()
