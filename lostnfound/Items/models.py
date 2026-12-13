from django.db import models

# Create your models here.
class Item(models.Model):
    Types= [('lost', 'Lost'), ('found', 'Found')]
    Status= [('carried','Carried by the finder'),
             ('handed','Handed to an authority'),
             ('left','Left at the location')]
    item_type = models.CharField(max_length=5, choices=Types)
    name = models.CharField(max_length=100)
    description = models.TextField()
    image = models.ImageField(upload_to='items/', blank=True, max_length=500)
    returned = models.BooleanField(default=False)
    mobile_number = models.CharField(max_length=15, blank=True, null=True)
    status = models.CharField(max_length=10, choices=Status, blank=True, null=True)
    location = models.CharField(max_length=200, blank=True, null=True)
    seen_at = models.DateField(blank=True, null=True)
    timestamp = models.DateTimeField(auto_now_add=True)
    def __str__(self):
        return self.name
    